const $=id=>document.getElementById(id);
const view=$('viewport'),detail=$('detail'),query=$('query'),results=$('results'),entriesBox=$('entries');
const colors=['#99adff','#59d9c6','#d2a3ff','#ffc075','#82cafa'];
let nodes=new Map(),edges=[],selected,width,height,x=0,y=0,z=1,worker;
let entries={declared:[],likely:[]},entryPaths=new Set(),trace=null;
function add(parent,tag,text='',cls=''){
  const el=document.createElement(tag);el.className=cls;el.textContent=text;parent.append(el);return el;
}
function show(message){$('notice').hidden=!message;$('notice').textContent=message}
function analyze(files,name,example=false){
  worker?.terminate();show('Mapping files locally…');
  worker=new Worker('scan.js');
  worker.onerror=()=>show('Parser unavailable. Reload and try again.');
  worker.onmessage=({data})=>{
    worker.terminate();
    if(data.error||!data.nodes.length)return show(data.error||'No JavaScript or TypeScript files found. Choose another folder.');
    show('');$('repo').textContent=name;$('badge').hidden=!example;
    query.value='';results.hidden=true;entriesBox.hidden=true;
    nodes=new Map(data.nodes.map(n=>[n.path,{...n,incoming:[]}]));
    for(const n of nodes.values())for(const path of n.imports)nodes.get(path).incoming.push(n.path);
    trace=null;updateTraceBar();
    entries=findEntries(data.package);
    entryPaths=new Set([...entries.declared,...entries.likely].filter(e=>e.path).map(e=>e.path));
    draw();renderEntries();fit();select(nodes.values().next().value);
  };
  worker.postMessage(files);
}
function findEntries(pkg){
  const declared=[],likely=new Map();
  if(pkg)for(const item of pkg.declared){
    const reason=`package.json ${item.field} → ${item.target}`;
    if(item.path&&nodes.has(item.path)){
      const found=declared.find(e=>e.path===item.path);
      if(found){if(!found.reasons.includes(reason))found.reasons.push(reason)}
      else declared.push({path:item.path,kind:'declared',reasons:[reason]});
    }else{
      const text=reason+' (not in the mapped files)';
      const found=declared.find(e=>e.path===null&&e.target===item.target);
      if(found){if(!found.reasons.includes(text))found.reasons.push(text)}
      else declared.push({path:null,target:item.target,kind:'declared',reasons:[text]});
    }
  }
  const note=(path,reason)=>{if(!likely.has(path))likely.set(path,[]);if(!likely.get(path).includes(reason))likely.get(path).push(reason)};
  if(pkg)for(const item of pkg.scripts)if(nodes.has(item.path))note(item.path,`Used by package.json script "${item.name}"`);
  const conventional=new Set(['index','main','app','server','client','cli','bootstrap','entry']);
  for(const n of nodes.values()){
    if(!n.incoming.length){
      const parts=n.path.split('/'),base=n.name.replace(/\.[^.]+$/,'');
      if((parts.length===1||(parts.length===2&&parts[0]==='src'))&&conventional.has(base))note(n.path,`Conventional start filename (${n.path})`);
    }
    for(const signal of n.signals||[])note(n.path,signal);
  }
  const likelyList=[...likely].filter(([path])=>!declared.some(e=>e.path===path)).map(([path,reasons])=>({path,kind:'likely',reasons}));
  return {declared,likely:likelyList};
}
function renderEntries(){
  entriesBox.replaceChildren();
  const {declared,likely}=entries;
  $('entryCount').textContent=declared.length+likely.length;
  if(!declared.length&&!likely.length){add(entriesBox,'p','No entry points found. Declared entries come from package.json; likely starts come from start scripts, common filenames and startup calls.');return}
  for(const [title,items,empty] of [['Declared in package.json',declared,'None declared in package.json.'],['Likely starts (guesses)',likely,'No likely starts detected.']]){
    const group=add(entriesBox,'div','','entry-group');add(group,'h4',title);
    if(!items.length){add(group,'p',empty);continue}
    for(const e of items){
      const main=add(group,'button','','entry-main');main.type='button';
      if(!e.path)main.disabled=true;
      add(main,'span',e.path||e.target,'entry-path');
      for(const reason of e.reasons)add(main,'span',reason,'entry-reason');
      if(e.path)main.onclick=()=>{entriesBox.hidden=true;jump(nodes.get(e.path))};
    }
  }
}
$('openFolder').onclick=()=>$('picker').click();
$('picker').onchange=e=>{
  const files=Array.from(e.target.files,f=>({name:f.name,webkitRelativePath:f.webkitRelativePath,file:f}));
  if(files.length)analyze(files,files[0].webkitRelativePath.split('/')[0]);
  e.target.value='';
};
$('demo').onclick=()=>{
  const sample={
    'package.json':`{"name":"storefront","main":"src/ui/index.ts","module":"dist/storefront.js","scripts":{"start":"tsx src/main.tsx"}}`,
    'src/main.tsx':`import {createRoot} from 'react-dom/client'; import './pages/Shop'; createRoot(document.body);`,
    'src/pages/Shop.tsx':`import {Cart} from '../ui'; import '../data/products';`,
    'src/pages/Orders.tsx':`import '../data/orders';`,
    'src/ui/index.ts':`export {Cart} from './Cart';`,
    'src/ui/Cart.tsx':`import '../lib/money';`,
    'src/data/products.ts':`import '../lib/http.js';`,
    'src/data/orders.ts':`import '../lib/http'; import './cache';`,
    'src/lib/http.ts':'export const url = "/";',
    'src/lib/money.js':'export const currency = "USD";'
  };
  analyze(Object.entries(sample).map(([name,text])=>({name,webkitRelativePath:'storefront/'+name,file:new Blob([text])})),'storefront',true);
};
function draw(){
  const folders=new Map();edges=[];selected=null;
  $('groups').replaceChildren();$('links').innerHTML='<defs><marker id="tip" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10Z" fill="#adc1ef"/></marker></defs>';
  for(const n of nodes.values()){
    const parts=n.path.split('/');n.name=parts.pop();const folder=parts.join('/')||'.';
    if(!folders.has(folder))folders.set(folder,[]);folders.get(folder).push(n);
  }
  const cols=Math.ceil(Math.sqrt(folders.size)),bottoms=Array(cols).fill(0);
  let i=0,missing=0;
  for(const [folder,files] of folders){
    const col=i%cols,left=col*300,top=bottoms[col];
    const box=add($('groups'),'div','','group');box.style.left=left+'px';box.style.top=top+'px';
    const tone=colors[i++%colors.length];box.style.setProperty('--tone',tone);
    add(add(box,'div','','folder'),'span',folder).title=folder;
    files.forEach((n,j)=>{
      Object.assign(n,{left,cy:top+64+j*49,tone});
      const btn=n.btn=add(box,'button','','node'+(entryPaths.has(n.path)?' entry':''));btn.title=n.path;
      add(btn,'i',n.name.split('.').pop().toUpperCase());add(btn,'span',n.name);
      if(n.missing.length)add(btn,'b','⚠','warn').title='Unresolved: '+n.missing.join(', ');
      missing+=n.missing.length;btn.onclick=()=>select(n);
    });
    bottoms[col]+=47+49*files.length+68;
  }
  width=cols*300-104;height=Math.max(...bottoms)-68;
  for(const a of nodes.values())for(const path of a.imports){
    const b=nodes.get(path),same=a.left===b.left,dir=a.left<b.left?1:same&&a.left===0?-1:same?1:-1;
    const start=a.left+(dir>0?184:12),end=b.left+((same?dir:-dir)>0?184:12);
    const bend=same?56:Math.abs(end-start)*.55;
    const line=document.createElementNS('http://www.w3.org/2000/svg','path');
    const dy=a===b?12:0;
    line.setAttribute('d',`M${start} ${a.cy-dy} C${start+dir*bend} ${a.cy-dy} ${end+(same?dir:-dir)*bend} ${b.cy+dy} ${end} ${b.cy+dy}`);
    line.setAttribute('fill','none');line.setAttribute('marker-end','url(#tip)');$('links').append(line);edges.push({a,b,line});
  }
  $('stats').textContent=`${nodes.size} files · ${edges.length} links`+(missing?` · ${missing} unresolved`:'');
}
function jump(n){
  results.hidden=true;query.value='';query.blur();select(n);
  z=Math.max(1,z);x=view.clientWidth/2-(n.left+98)*z;y=view.clientHeight/2-n.cy*z;transform();
}
function link(parent,path){const n=nodes.get(path);const btn=add(parent,'button',path);btn.onclick=()=>jump(n)}
function reachableFrom(path){
  const seen=new Set([path]),stack=[path];
  while(stack.length){const n=nodes.get(stack.pop());for(const next of n.imports)if(!seen.has(next)){seen.add(next);stack.push(next)}}
  return seen;
}
function updateTraceBar(){
  $('tracebar').hidden=!trace;
  if(trace)$('tracetext').textContent=`Following imports from ${trace.start} · ${trace.reachable.size} files`;
}
function traceFrom(path){
  if(trace&&trace.start===path)trace=null;
  else trace={start:path,reachable:reachableFrom(path)};
  updateTraceBar();paint();
}
function paint(){
  for(const n of nodes.values()){
    n.btn.classList.toggle('selected',n===selected);
    n.btn.classList.toggle('traced',!!trace&&trace.reachable.has(n.path));
    n.btn.classList.toggle('dim',!!trace&&!trace.reachable.has(n.path)&&n!==selected);
  }
  for(const {a,b,line} of edges){
    const active=selected&&(selected===a||selected===b);
    const inTrace=!trace||(trace.reachable.has(a.path)&&trace.reachable.has(b.path));
    line.setAttribute('stroke',active?selected.tone:'#7386a8');
    line.setAttribute('stroke-width',active?'2.6':'1.8');
    line.style.opacity=inTrace?(active?1:.7):(active?.35:.07);
  }
}
function select(n){
  selected=n;paint();
  detail.replaceChildren();detail.style.setProperty('--tone',n.tone);
  const heading=add(detail,'h2');add(heading,'i',n.name.split('.').pop().toUpperCase());add(heading,'span',n.name);add(detail,'p',n.path);
  const active=trace&&trace.start===n.path;
  const actions=add(detail,'div','','actions');
  const follow=add(actions,'button',active?'Stop following imports':'Follow imports','follow');follow.type='button';
  follow.setAttribute('aria-pressed',active?'true':'false');
  follow.onclick=()=>{traceFrom(n.path);select(n)};
  if(n.missing.length){add(detail,'h3','Unresolved','warn');for(const spec of n.missing)add(detail,'p',spec,'warn')}
  for(const [label,paths] of [['Imports',n.imports],['Imported by',n.incoming]]){
    add(detail,'h3',`${label} (${paths.length})`);if(!paths.length)add(detail,'p','None');for(const path of paths)link(detail,path);
  }
  detail.scrollTop=0;
}
$('entriesBtn').onclick=()=>{entriesBox.hidden=!entriesBox.hidden};
$('traceoff').onclick=()=>{trace=null;updateTraceBar();if(selected)select(selected)};
query.oninput=query.onfocus=()=>{
  const term=query.value.trim().toLowerCase();results.hidden=!term;results.replaceChildren();if(!term)return;
  for(const path of nodes.keys())if(path.toLowerCase().includes(term))link(results,path);
  if(!results.childElementCount)add(results,'p','No matching files');
};
query.onkeydown=e=>{if(e.key==='Enter')results.querySelector('button')?.click();if(e.key==='Escape')results.hidden=true};
document.addEventListener('pointerdown',e=>{
  if(!e.target.closest('.search'))results.hidden=true;
  if(!e.target.closest('#entries')&&!e.target.closest('#entriesBtn'))entriesBox.hidden=true;
});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){results.hidden=true;entriesBox.hidden=true}});
function transform(){ $('world').style.transform=`translate(${x}px,${y}px) scale(${z})`;$('fit').textContent=Math.round(z*100)+'%' }
function fit(){if(!width)return;z=Math.min(1.35,view.clientWidth/(width+98),Math.max(1,view.clientHeight-58)/(height+24));x=(view.clientWidth-width*z)/2;y=(view.clientHeight-48-height*z)/2;transform()}
function zoom(mult,cx=view.clientWidth/2,cy=view.clientHeight/2){const next=Math.max(.00001,Math.min(4,z*mult));x=cx-(cx-x)*next/z;y=cy-(cy-y)*next/z;z=next;transform()}
$('fit').onclick=fit;$('plus').onclick=()=>zoom(1.3);$('minus').onclick=()=>zoom(1/1.3);
view.onwheel=e=>{e.preventDefault();const r=view.getBoundingClientRect();zoom(Math.exp(-e.deltaY*.002),e.clientX-r.left,e.clientY-r.top)};
let drag;
view.onpointerdown=e=>{if(e.target.closest('button,#tracebar'))return;view.setPointerCapture(e.pointerId);drag=[e.clientX-x,e.clientY-y]};
view.onpointermove=e=>{if(drag&&view.hasPointerCapture(e.pointerId)){x=e.clientX-drag[0];y=e.clientY-drag[1];transform()}};
view.onlostpointercapture=()=>drag=null;
new ResizeObserver(fit).observe(view);$('demo').click();
