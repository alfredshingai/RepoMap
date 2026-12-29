// Parse in a dedicated worker. Selected files are only ever read as text.
importScripts('typescript.js');
const extensions=['ts','tsx','js','jsx','mts','cts','mjs','cjs','d.ts'];
const ignored=/^(node_modules|bower_components|vendor|dist|build|out|coverage|target|\.git|\.next|\.nuxt|\.output|\.cache|\.yarn|\.turbo|\.parcel-cache|\.svelte-kit|\.vite|storybook-static)$/i;
function resolve(files,path,spec){
  const parts=path.split('/').slice(0,-1);
  for(const segment of spec.split('/')){
    if(segment==='..'){if(!parts.length)return;parts.pop()}
    else if(segment && segment!=='.') parts.push(segment);
  }
  const base=parts.join('/');
  const choices=[base];
  const replacement={js:['ts','tsx','d.ts'],jsx:['tsx'],mjs:['mts'],cjs:['cts']}[base.split('.').pop()];
  if(Array.isArray(replacement))for(const ext of replacement)choices.push(base.replace(/\.[^.]+$/,'.'+ext));
  for(const ext of extensions)choices.push(base+'.'+ext);
  for(const ext of extensions)choices.push((base?base+'/':'')+'index.'+ext);
  return choices.find(p=>files.has(p));
}
function inspect(path,text){
  const source=ts.createSourceFile(path,text,ts.ScriptTarget.Latest);
  const specs=new Set(),signals=[];
  if(/^#!.*\bnode\b/.test(text.split('\n',1)[0]))signals.push('Node shebang');
  let mainCheck=false;
  function visit(node){
    let arg;
    if(ts.isImportDeclaration(node)||ts.isExportDeclaration(node))arg=node.moduleSpecifier;
    else if(ts.isExternalModuleReference(node))arg=node.expression;
    else if(ts.isImportTypeNode(node))arg=node.argument.literal;
    else if(ts.isCallExpression(node) && (node.expression.kind===ts.SyntaxKind.ImportKeyword || (ts.isIdentifier(node.expression)&&node.expression.text==='require')))arg=node.arguments[0];
    if(arg && ts.isStringLiteralLike(arg) && /^\.{1,2}(\/|$)/.test(arg.text))specs.add(arg.text);
    if(ts.isCallExpression(node)){
      const callee=node.expression.getText(source).replace(/\s+/g,'');
      if(/^(createRoot|hydrateRoot|createApp|bootstrapApplication|Deno\.serve|Bun\.serve)$/.test(callee)||/^(.*\.)?(createServer|listen)$/.test(callee)||/^ReactDOM\.(render|hydrate)$/.test(callee))signals.push('Calls '+callee+'()');
    }
    if(ts.isBinaryExpression(node) && (node.operatorToken.kind===ts.SyntaxKind.EqualsEqualsEqualsToken||node.operatorToken.kind===ts.SyntaxKind.EqualsEqualsToken)){
      const left=node.left.getText(source).replace(/\s+/g,''),right=node.right.getText(source).replace(/\s+/g,'');
      if((left==='require.main'&&right==='module')||(left==='module'&&right==='require.main'))mainCheck=true;
    }
    ts.forEachChild(node,visit);
  }
  visit(source);
  if(mainCheck)signals.push('Checks require.main === module');
  return {specs,signals:[...new Set(signals)]};
}
onmessage=async ({data})=>{
  try{
    const files=new Map();let pkgFile=null;
    for(const file of data){
      const parts=file.webkitRelativePath.split('/').slice(1);
      if(parts.length===1&&parts[0]==='package.json'){pkgFile=file.file;continue}
      if(parts.slice(0,-1).some(p=>ignored.test(p)) || !/\.[cm]?[jt]sx?$/i.test(file.name) || /\.min\.js$/i.test(file.name))continue;
      files.set(parts.join('/'),file.file);
    }
    const nodes=[];
    for(const [path,file] of files){
      const {specs,signals}=inspect(path,await file.text());
      const imports=new Set(),missing=[];
      for(const spec of specs){
        const match=resolve(files,path,spec);
        if(match)imports.add(match);else missing.push(spec);
      }
      nodes.push({path,imports:[...imports],missing,signals});
    }
    let manifest=null;
    if(pkgFile){try{const parsed=JSON.parse(await pkgFile.text());if(parsed&&typeof parsed==='object'&&!Array.isArray(parsed))manifest=parsed}catch{}}
    let declared=[],scripts=[];
    if(manifest){
      function addDeclared(field,target){
        if(typeof target!=='string'||!target)return;
        const path=resolve(files,'package.json',target.startsWith('.')?target:'./'+target);
        declared.push({field,target,path:path||null});
      }
      addDeclared('main',manifest.main);
      addDeclared('module',manifest.module);
      if(typeof manifest.browser==='string')addDeclared('browser',manifest.browser);
      if(manifest.exports)(function walk(value,label){
        if(typeof value==='string'){if(value.startsWith('./'))addDeclared(label,value);return}
        if(Array.isArray(value)){value.forEach(item=>walk(item,label));return}
        if(value&&typeof value==='object')for(const [key,item] of Object.entries(value))walk(item,key.startsWith('.')?`${label}[${JSON.stringify(key)}]`:`${label} (${key})`);
      })(manifest.exports,'exports');
      if(typeof manifest.bin==='string')addDeclared('bin',manifest.bin);
      else if(manifest.bin&&typeof manifest.bin==='object')for(const [name,value] of Object.entries(manifest.bin))addDeclared(`bin "${name}"`,value);
      if(manifest.scripts&&typeof manifest.scripts==='object')for(const [name,command] of Object.entries(manifest.scripts)){
        if(typeof command!=='string'||!/^(start|dev|serve|preview|launch|run)([:_-].*)?$/i.test(name))continue;
        for(const token of command.split(/[\s;&|()]+/)){
          const clean=token.replace(/^['"]|['"]$/g,'');
          if(!clean||clean.startsWith('-')||!/^[.\w@\/-]+\.(?:[cm]?[jt]sx?)$/i.test(clean))continue;
          const path=resolve(files,'package.json',clean.startsWith('.')?clean:'./'+clean);
          if(path&&!scripts.some(s=>s.name===name&&s.path===path))scripts.push({name,path});
        }
      }
    }
    postMessage({nodes,package:manifest?{declared,scripts}:null});
  }catch{postMessage({error:'Could not read the project. Check file access and try again.'})}
};
