import {mkdirSync,copyFileSync} from 'node:fs';
mkdirSync('dist',{recursive:true});
for(const file of ['index.html','style.css','map.js','scan.js']) copyFileSync(file,`dist/${file}`);
for(const file of ['lib/typescript.js','LICENSE.txt','ThirdPartyNoticeText.txt']) copyFileSync(`node_modules/typescript/${file}`,`dist/${file.split('/').pop()}`);
