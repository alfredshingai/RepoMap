"""Self-contained offline interactive map (single HTML file, no network)."""

import html
import json

CSS = r"""
*{box-sizing:border-box}body{margin:0;background:#10141e;color:#edf1fb;font:14px system-ui,sans-serif;--line:#2a3242;--muted:#9daac0}
header,strong,button,.toolbar,#zoom,.folder,h2{display:flex;align-items:center;gap:9px}
header{height:66px;padding:0 24px;border-bottom:1px solid var(--line)}
strong{font-size:21px;letter-spacing:-.8px;margin-right:auto}
.tag{font-size:12px;color:var(--muted);margin-right:16px}
button,input{font:inherit;color:inherit;border:1px solid var(--line);background:#191f2c;border-radius:8px;padding:10px 14px}
button{cursor:pointer;font-weight:550;justify-content:center}button:hover{background:#293345}
main{height:calc(100dvh - 66px);display:grid;grid-template-columns:minmax(0,1fr) 290px}
section{position:relative;overflow:hidden;background:radial-gradient(#252d3c .9px,transparent 1px) center/19px 19px #0b0f18}
.toolbar{position:absolute;inset:0 0 auto;z-index:2;padding:20px 24px;justify-content:space-between;background:linear-gradient(#0b0f18 60%,transparent)}
.toolbar>div:first-child{min-width:0}#repo{font-size:18px;display:inline-block;max-width:70%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:middle}
small{background:#242e48;color:#b4c4ff;padding:3px 6px;border-radius:5px;font-size:11px}
#stats,p,.folder{font-size:12px;color:var(--muted);margin-top:5px}
.search{position:relative}input{width:220px;background:#141a26}
#results,#notice{position:absolute;background:#191f2c;border:1px solid var(--line);border-radius:10px;box-shadow:0 12px 28px #0006;padding:6px;z-index:3}
#results{right:0;width:min(310px,90vw);max-height:40vh;overflow:auto;top:44px}
#viewport{position:absolute;inset:77px 0 0;overflow:hidden;touch-action:none;cursor:grab;user-select:none}
#world{position:absolute;transform-origin:0 0}#links{position:absolute;overflow:visible;pointer-events:none}
.group{position:absolute;width:196px;background:color-mix(in srgb,var(--tone) 7%,#101621);border:1px solid color-mix(in srgb,var(--tone) 40%,#131927);border-radius:14px;padding:11px}
.folder{height:22px;margin:0 0 9px 2px;color:var(--tone);font-weight:600}
.folder:before{content:'';background:currentColor;width:16px;height:13px;clip-path:polygon(0 0,42% 0,56% 18%,100% 18%,100% 100%,0 100%);border-radius:2px}
.folder span,.node span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.node{background:#202838;border-color:#374257;height:41px;width:100%;justify-content:start;font:13px ui-monospace,monospace;padding:8px;box-shadow:0 2px 4px #0003}
.node+.node{margin-top:8px}.node.selected{border-color:var(--tone);box-shadow:0 0 0 2px color-mix(in srgb,var(--tone) 24%,transparent)}
i{font:bold 11px system-ui;background:var(--tone);color:#0c1521;padding:4px;border-radius:4px;min-width:23px;text-align:center}
.warn{color:#ffc077;overflow-wrap:anywhere}.node .warn{margin-left:auto}
#zoom{position:absolute;bottom:16px;left:16px;gap:0;border:1px solid #384153;border-radius:9px;overflow:hidden}
#zoom button{border:none;border-radius:0;height:38px;font-size:18px}#zoom #fit{font-size:12px;padding:0 6px}
aside{padding:22px;overflow:auto;border-left:1px solid var(--line);overflow-wrap:anywhere}
h2{margin:0;font-size:18px}h3{font-size:13px;border-top:1px solid var(--line);padding-top:19px;margin:20px 0 8px}
p{line-height:1.6}aside button,#results button{width:100%;text-align:left;justify-content:start;background:transparent;border:none;font:13px ui-monospace,monospace;padding:9px 4px;overflow-wrap:anywhere}
aside button:hover,#results button:hover{background:#242c3e}
#links{z-index:1}#zoom{z-index:1}#stats{white-space:normal}h2 span{min-width:0}
.tools{position:relative;display:flex;align-items:center;gap:8px}
#entriesBtn{padding:9px 12px;font-size:13px}
#entriesBtn b{font:600 11px system-ui;background:#242e48;color:#b4c4ff;border-radius:5px;padding:2px 5px;min-width:18px;text-align:center}
#entries{position:absolute;right:0;top:44px;width:min(360px,92vw);max-height:55vh;overflow:auto;background:#191f2c;border:1px solid var(--line);border-radius:10px;box-shadow:0 12px 28px #0006;padding:12px;z-index:6}
#entries h4{margin:0 0 8px;font-size:12px;color:var(--muted);font-weight:650}#entries p{margin:6px 0 0}
.entry-group+.entry-group{margin-top:14px;border-top:1px solid var(--line);padding-top:12px}
.entry-main{width:100%;display:flex;flex-direction:column;align-items:flex-start;gap:3px;background:#141a26;padding:8px 10px;text-align:left;font-weight:400}
.entry-main:hover{background:#242c3e}.entry-main:disabled{opacity:.65;cursor:default}
.entry-path{font:12px ui-monospace,monospace;color:#dbe5fa;overflow-wrap:anywhere}.entry-reason{font-size:11px;color:var(--muted);overflow-wrap:anywhere}
.entry-main+.entry-main{margin-top:6px}
.node.entry{border-left:3px solid var(--tone)}.node.traced{background:color-mix(in srgb,var(--tone) 15%,#202838);border-color:color-mix(in srgb,var(--tone) 55%,#374257)}
.node.dim{opacity:.22}.actions{margin:12px 0 0}
.follow{width:100%;justify-content:center;background:#a6b7ff;color:#101939;border:none;padding:9px 12px}.follow:hover{background:#bdcaff}
.follow[aria-pressed=true]{background:#28344e;color:#edf1fb}.follow[aria-pressed=true]:hover{background:#33415e}
#tracebar{position:absolute;top:10px;left:50%;transform:translateX(-50%);z-index:2;display:flex;align-items:center;gap:8px;max-width:calc(100% - 24px);background:#1c2536f2;border:1px solid #3a4863;border-radius:999px;padding:5px 6px 5px 13px;font-size:12px}
#tracetext{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
#traceoff{border-radius:999px;padding:5px 11px;font-size:12px;flex:none}
@media(max-width:760px){header{height:58px;padding:0 12px;gap:6px}strong{font-size:18px;gap:5px}.tag{display:none}header button{padding:9px;font-size:12px}
main{height:calc(100dvh - 58px);grid-template-columns:100%;grid-template-rows:minmax(0,1fr) min(27dvh,220px)}aside{border-top:1px solid var(--line);padding:14px 18px}
.toolbar{padding:14px}.toolbar input{width:132px;font-size:16px;padding:8px}#repo{font-size:15px;max-width:55%}#stats{font-size:11px}#viewport{top:63px}
#zoom{bottom:8px;left:8px}h3{margin-top:10px;padding-top:10px}#entries{width:min(330px,88vw)}}
[hidden]{display:none!important}
"""

BODY = r"""
<header><strong><svg width="30" height="30" viewBox="0 0 30 30" fill="none" stroke="#94aaff" stroke-width="2.6"><path d="M15 8v7H5v8m10-8h10v8"/><g fill="#94aaff"><rect x="11" y="2" width="8" height="6" rx="2"/><rect x="2" y="21" width="6" height="6" rx="2"/><rect x="22" y="21" width="6" height="6" rx="2"/></g></svg><span id="title">RepoMap</span></strong><span class="tag" id="tag"></span><div class="tools"><button id="entriesBtn" type="button" title="Entry points"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 21h16M6 21V3h9v18"/><circle cx="12.5" cy="12" r="1" fill="currentColor" stroke="none"/></svg><span class="label">Entry points</span><b id="entryCount">0</b></button><div class="search"><input id="query" type="search" placeholder="Search files" aria-label="Search files"><div id="results" hidden></div></div><div id="entries" hidden></div></div></header>
<main><section><div class="toolbar"><div><b id="repo"></b> <small id="badge">Offline map</small><div id="stats"></div></div></div>
<div id="viewport"><div id="world"><svg id="links" xmlns="http://www.w3.org/2000/svg"></svg><div id="groups"></div></div><div id="tracebar" hidden><span id="tracetext"></span><button id="traceoff" type="button">Stop</button></div></div>
<div id="notice" role="status" hidden></div><div id="zoom"><button id="minus" aria-label="Zoom out">−</button><button id="fit" title="Fit map" aria-label="Fit map"></button><button id="plus" aria-label="Zoom in">+</button></div></section><aside id="detail"></aside></main>
"""

SCRIPT = r"""
const DATA = /*__DATA__*/null;
const $=id=>document.getElementById(id);
const view=$('viewport'),detail=$('detail'),query=$('query'),results=$('results'),entriesBox=$('entries');
const colors=['#99adff','#59d9c6','#d2a3ff','#ffc075','#82cafa'];
let nodes=new Map(),edges=[],selected,width,height,x=0,y=0,z=1,trace=null;
const entries=DATA.entries||{declared:[],likely:[]};
const entryPaths=new Set([...(entries.declared||[]),...(entries.likely||[])].filter(e=>e.path&&DATA.nodes.some(n=>n.path===e.path)).map(e=>e.path));
function add(parent,tag,text='',cls=''){const el=document.createElement(tag);el.className=cls;el.textContent=text;parent.append(el);return el}
function show(msg){$('notice').hidden=!msg;$('notice').textContent=msg}
function boot(){
  $('title').textContent='RepoMap';
  $('repo').textContent=DATA.name||'repository';
  for(const n of DATA.nodes){nodes.set(n.path,{...n,incoming:n.incoming||[]})}
  if(!nodes.size){show('No source files were mapped.');return}
  draw();renderEntries();fit();
  const first=[...entryPaths][0]||DATA.nodes[0].path;
  select(nodes.get(first));
}
function draw(){
  const folders=new Map();edges=[];selected=null;
  $('groups').replaceChildren();
  $('links').innerHTML='<defs><marker id="tip" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10Z" fill="#adc1ef"/></marker></defs>';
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
      const btn=n.btn=add(box,'button','','node'+(entryPaths.has(n.path)?' entry':''));btn.type='button';btn.title=n.path;
      add(btn,'i',(n.lang||n.path.split('.').pop()||'').slice(0,2).toUpperCase());
      add(btn,'span',n.name);
      if(n.missing&&n.missing.length)add(btn,'b','⚠','warn').title='Unresolved: '+n.missing.join(', ');
      missing+=(n.missing||[]).length;btn.onclick=()=>select(n);
    });
    bottoms[col]+=47+49*files.length+68;
  }
  width=cols*300-104;height=Math.max(...bottoms)-68;
  for(const a of nodes.values())for(const path of a.imports){
    const b=nodes.get(path);if(!b)continue;
    const same=a.left===b.left,dir=a.left<b.left?1:same&&a.left===0?-1:same?1:-1;
    const start=a.left+(dir>0?184:12),end=b.left+((same?dir:-dir)>0?184:12);
    const bend=same?56:Math.abs(end-start)*.55;
    const line=document.createElementNS('http://www.w3.org/2000/svg','path');
    const dy=a===b?12:0;
    line.setAttribute('d',`M${start} ${a.cy-dy} C${start+dir*bend} ${a.cy-dy} ${end+(same?dir:-dir)*bend} ${b.cy+dy} ${end} ${b.cy+dy}`);
    line.setAttribute('fill','none');line.setAttribute('marker-end','url(#tip)');line.setAttribute('stroke','#7386a8');
    $('links').append(line);edges.push({a,b,line});
  }
  const s=DATA.summary||{};
  $('stats').textContent=`${nodes.size} files · ${edges.length} links`+(missing?` · ${missing} unresolved`:'')+(s.cycles?` · ${s.cycles} cycle groups`:'');
  $('tag').textContent='Generated by RepoMap · works offline';
}
function link(parent,path){const n=nodes.get(path);if(!n)return;const btn=add(parent,'button',path);btn.type='button';btn.onclick=()=>jump(n)}
function reachableFrom(path){
  const seen=new Set([path]),stack=[path];
  while(stack.length){const n=nodes.get(stack.pop());for(const next of n.imports){if(!seen.has(next)){seen.add(next);stack.push(next)}}}
  return seen;
}
function updateTraceBar(){$('tracebar').hidden=!trace;if(trace)$('tracetext').textContent=`Following imports from ${trace.start} · ${trace.reachable.size} files`}
function traceFrom(path){trace=trace&&trace.start===path?null:{start:path,reachable:reachableFrom(path)};updateTraceBar();paint()}
function paint(){
  for(const n of nodes.values()){
    if(!n.btn)continue;
    n.btn.classList.toggle('selected',n===selected);
    n.btn.classList.toggle('traced',!!trace&&trace.reachable.has(n.path));
    n.btn.classList.toggle('dim',!!trace&&!trace.reachable.has(n.path)&&n!==selected);
  }
  for(const {a,b,line} of edges){
    if(!line)continue;
    const active=selected&&(selected===a||selected===b);
    const inTrace=!trace||(trace.reachable.has(a.path)&&trace.reachable.has(b.path));
    line.setAttribute('stroke',active?selected.tone:'#7386a8');
    line.setAttribute('stroke-width',active?'2.6':'1.8');
    line.style.opacity=inTrace?(active?1:.7):(active?.35:.07);
  }
}
function select(n){
  if(!n)return;selected=n;paint();
  detail.replaceChildren();detail.style.setProperty('--tone',n.tone);
  const heading=add(detail,'h2');add(heading,'i',(n.lang||'').slice(0,2).toUpperCase());add(heading,'span',n.name);add(detail,'p',n.path);
  const active=trace&&trace.start===n.path;
  const actions=add(detail,'div','','actions');
  const follow=add(actions,'button',active?'Stop following imports':'Follow imports','follow');follow.type='button';
  follow.setAttribute('aria-pressed',active?'true':'false');
  follow.onclick=()=>{traceFrom(n.path);select(n)};
  if(n.missing&&n.missing.length){add(detail,'h3','Unresolved','warn');for(const spec of n.missing)add(detail,'p',spec,'warn')}
  for(const [label,paths] of [['Imports',n.imports],['Imported by',n.incoming]]){
    const known=(paths||[]).filter(p=>nodes.has(p));
    add(detail,'h3',`${label} (${known.length})`);if(!known.length)add(detail,'p','None');
    for(const path of known)link(detail,path);
  }
  detail.scrollTop=0;
}
function jump(n){
  if(!n)return;results.hidden=true;query.value='';query.blur();select(n);
  z=Math.max(1,z);x=view.clientWidth/2-(n.left+98)*z;y=view.clientHeight/2-n.cy*z;transform();
}
function renderEntries(){
  entriesBox.replaceChildren();
  const declared=entries.declared||[],likely=entries.likely||[];
  $('entryCount').textContent=declared.length+likely.length;
  if(!declared.length&&!likely.length){add(entriesBox,'p','No entry points found. Declared targets come from project manifests; likely starts come from scripts, conventions and startup calls.');return}
  for(const [title,items,empty] of [['Declared in manifests',declared,'None declared.'],['Likely starts (guesses)',likely,'No likely starts detected.']]){
    const group=add(entriesBox,'div','','entry-group');add(group,'h4',title);
    if(!items.length){add(group,'p',empty);continue}
    for(const e of items){
      const main=add(group,'button','','entry-main');main.type='button';
      const mapped=e.path&&nodes.has(e.path);
      if(!mapped)main.disabled=true;
      add(main,'span',e.path||e.target||'', 'entry-path');
      for(const reason of e.reasons||[])add(main,'span',reason,'entry-reason');
      if(mapped)main.onclick=()=>{entriesBox.hidden=true;jump(nodes.get(e.path))};
    }
  }
}
$('entriesBtn').onclick=()=>{entriesBox.hidden=!entriesBox.hidden};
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
function transform(){$('world').style.transform=`translate(${x}px,${y}px) scale(${z})`;$('fit').textContent=Math.round(z*100)+'%'}
function fit(){if(!width)return;z=Math.min(1.35,view.clientWidth/(width+98),Math.max(1,view.clientHeight-58)/(height+24));x=(view.clientWidth-width*z)/2;y=(view.clientHeight-48-height*z)/2;transform()}
function zoom(mult,cx=view.clientWidth/2,cy=view.clientHeight/2){const next=Math.max(.00001,Math.min(4,z*mult));x=cx-(cx-x)*next/z;y=cy-(cy-y)*next/z;z=next;transform()}
$('fit').onclick=fit;$('plus').onclick=()=>zoom(1.3);$('minus').onclick=()=>zoom(1/1.3);
view.onwheel=e=>{e.preventDefault();const r=view.getBoundingClientRect();zoom(Math.exp(-e.deltaY*.002),e.clientX-r.left,e.clientY-r.top)};
let drag;
view.onpointerdown=e=>{if(e.target.closest('button,#tracebar'))return;view.setPointerCapture(e.pointerId);drag=[e.clientX-x,e.clientY-y]};
view.onpointermove=e=>{if(drag&&view.hasPointerCapture(e.pointerId)){x=e.clientX-drag[0];y=e.clientY-drag[1];transform()}};
view.onlostpointercapture=()=>drag=null;
$('traceoff').onclick=()=>{trace=null;updateTraceBar();if(selected)select(selected)};
new ResizeObserver(()=>{if(width)fit()}).observe(view);
boot();
"""


def build_html(data):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    script = SCRIPT.replace("/*__DATA__*/null", payload)
    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'\">"
        f"<title>RepoMap: {html.escape(data.get('name', 'repository'))}</title>"
        f"<style>{CSS}</style></head><body>{BODY}"
        f"<script>{script}</script></body></html>"
    )
