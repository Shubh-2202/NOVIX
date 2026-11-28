#!/usr/bin/env node
'use strict';
// Dependency-free NOVIX Language Server Protocol (LSP) server over stdio.
const fs=require('fs'),path=require('path'),url=require('url');
const parser=require('./novix_parser');
let input=Buffer.alloc(0),rootPath=process.cwd(),shutdown=false;
const docs=new Map();
const legend=['namespace','class','interface','function','parameter','variable','property','keyword','number','string','operator'];
function send(message){const body=Buffer.from(JSON.stringify(message));process.stdout.write(`Content-Length: ${body.length}\r\n\r\n`);process.stdout.write(body);}
function response(id,result){send({jsonrpc:'2.0',id,result});}
function error(id,code,message){send({jsonrpc:'2.0',id,error:{code,message}});}
function notify(method,params){send({jsonrpc:'2.0',method,params});}
function uriPath(uri){try{return url.fileURLToPath(uri);}catch{return uri;}}
function pathUri(p){return url.pathToFileURL(p).toString();}
function readDoc(uri){if(docs.has(uri))return docs.get(uri);const p=uriPath(uri);try{const text=fs.readFileSync(p,'utf8');const d={uri,text,version:0,model:parser.analyze(text)};docs.set(uri,d);return d;}catch{return null;}}
function workspaceDocs(){const found=new Map(docs);let count=0;function walk(dir){if(count>=500)return;let entries;try{entries=fs.readdirSync(dir,{withFileTypes:true});}catch{return;}for(const e of entries){if(count>=500)break;if(e.name==='node_modules'||e.name==='.git'||e.name==='.vscode'||e.name==='__pycache__')continue;const p=path.join(dir,e.name);if(e.isDirectory())walk(p);else if(e.isFile()&&e.name.endsWith('.nvx')){const u=pathUri(p);if(!found.has(u)){const d=readDoc(u);if(d)found.set(u,d);}count++;}}}walk(rootPath);return [...found.values()];}
function wordAt(doc,pos){const lines=doc.text.split('\n'),line=lines[pos.line]||'',c=Math.max(0,Math.min(pos.character,line.length));let a=c,b=c;while(a>0&&/[A-Za-z0-9_]/.test(line[a-1]))a--;while(b<line.length&&/[A-Za-z0-9_]/.test(line[b]))b++;return {name:line.slice(a,b),start:doc.model.starts[pos.line]+a,end:doc.model.starts[pos.line]+b};}
function range(doc,start,end){return {start:parser.posAt(doc.model.starts,start),end:parser.posAt(doc.model.starts,end)};}
function tokenAt(doc,offset){return doc.model.tokens.find(t=>t.start<=offset&&offset<=t.end);}
function diagParams(doc){return doc.model.diagnostics.map(d=>({range:range(doc,d.start,d.end),severity:d.severity===1?1:d.severity===3?3:2,code:d.code,source:'novix',message:d.message}));}
function publish(doc){notify('textDocument/publishDiagnostics',{uri:doc.uri,diagnostics:diagParams(doc)});}
function allSymbols(){const out=[];for(const d of workspaceDocs())for(const s of d.model.symbols)out.push({doc:d,symbol:s});return out;}
function scopeDescendant(model, child, ancestor){let cur=child;while(cur!==null&&cur!==undefined){if(cur===ancestor)return true;cur=model.scopes[cur]?.parent;}return false;}
function resolveOccurrences(name){const all=workspaceDocs(),decls=[];for(const d of all)for(const s of d.model.symbols)if(s.name===name)decls.push({doc:d,symbol:s});if(decls.length!==1)return {decl:null,locations:[],ambiguous:decls.length>1};const target=decls[0],global=['fn','class','interface'].includes(target.symbol.kind),locations=[];for(const d of all){if(!global&&d.uri!==target.doc.uri)continue;for(let i=0;i<d.model.tokens.length;i++){const t=d.model.tokens[i];if(t.kind!=='identifier'||t.value!==name)continue;if(global){const conflicting=d.model.symbols.some(s=>s.name===name&&(d.uri!==target.doc.uri||s.start!==target.symbol.start));if(conflicting)continue;}else{const sc=d.model.scopeAt[i]||0;if(!scopeDescendant(d.model,sc,target.symbol.scope))continue;}locations.push({uri:d.uri,range:range(d,t.start,t.end)});}}return {decl:target,locations,ambiguous:false};}
function semanticTokens(doc){const data=[];let lastLine=0,lastChar=0;for(const t of doc.model.semantic.sort((a,b)=>a.start-b.start)){const p=parser.posAt(doc.model.starts,t.start),type=t.type==='fn'?'function':t.type==='class'?'class':t.type==='interface'?'interface':t.type;const ti=legend.indexOf(type);if(ti<0)continue;const dl=p.line-lastLine,dc=dl===0?p.character-lastChar:p.character;data.push(dl,dc,t.length,ti,0);lastLine=p.line;lastChar=p.character;}return {data};}
function handle(method,params){
  if(method==='initialize'){rootPath=params.rootUri?uriPath(params.rootUri):params.rootPath||process.cwd();return {capabilities:{textDocumentSync:2,completionProvider:{triggerCharacters:['.']},hoverProvider:true,definitionProvider:true,referencesProvider:true,renameProvider:{prepareProvider:true},documentSymbolProvider:true,workspaceSymbolProvider:{},semanticTokensProvider:{legend:{tokenTypes:legend,tokenModifiers:[]},full:true},inlayHintProvider:true},serverInfo:{name:'NOVIX Language Server',version:'1.8.0'}};}
  if(method==='initialized')return null;
  if(method==='shutdown'){shutdown=true;return null;}
  if(method==='exit'){process.exit(shutdown?0:1);}
  if(method==='textDocument/didOpen'){const td=params.textDocument,d={uri:td.uri,text:td.text,version:td.version||0};d.model=parser.analyze(d.text);docs.set(d.uri,d);publish(d);return null;}
  if(method==='textDocument/didChange'){const uri0=params.textDocument.uri,d=docs.get(uri0);if(!d)return null;for(const c of params.contentChanges||[]){if(!c.range)d.text=c.text;else{const starts=parser.lineStarts(d.text),a=starts[c.range.start.line]+c.range.start.character,b=starts[c.range.end.line]+c.range.end.character;d.text=d.text.slice(0,a)+c.text+d.text.slice(b);}}d.version=params.textDocument.version||d.version+1;d.model=parser.analyze(d.text);publish(d);return null;}
  if(method==='textDocument/didClose'){const d=docs.get(params.textDocument.uri);docs.delete(params.textDocument.uri);if(d)notify('textDocument/publishDiagnostics',{uri:d.uri,diagnostics:[]});return null;}
  if(method==='workspace/didChangeWatchedFiles')return null;
  const uri0=params.textDocument&&params.textDocument.uri;const doc=uri0?readDoc(uri0):null;
  if(method==='textDocument/completion'){if(!doc)return {isIncomplete:false,items:[]};const syms=allSymbols(),items=[...new Set([...parser.BUILTINS,...syms.map(x=>x.symbol.name)])].map(label=>({label,kind:parser.BUILTINS.has(label)?3:6,detail:syms.find(x=>x.symbol.name===label)?.symbol.type||'NOVIX symbol'}));return {isIncomplete:false,items};}
  if(method==='textDocument/semanticTokens/full')return doc?semanticTokens(doc):{data:[]};
  if(method==='textDocument/documentSymbol'){if(!doc)return [];return doc.model.symbols.map(s=>({name:s.name,kind:s.kind==='class'?5:s.kind==='interface'?11:s.kind==='fn'?12:13,range:range(doc,s.start,s.end),selectionRange:range(doc,s.start,s.end)}));}
  if(method==='workspace/symbol'){const q=(params.query||'').toLowerCase();return allSymbols().filter(x=>x.symbol.name.toLowerCase().includes(q)).map(x=>({name:x.symbol.name,kind:x.symbol.kind==='class'?5:x.symbol.kind==='fn'?12:13,location:{uri:x.doc.uri,range:range(x.doc,x.symbol.start,x.symbol.end)}}));}
  if(method==='textDocument/hover'){if(!doc)return null;const w=wordAt(doc,params.position);if(!w.name)return null;const s=allSymbols().find(x=>x.symbol.name===w.name);return {contents:{kind:'markdown',value:s?`[1m${s.symbol.kind} ${w.name}[0m\n\nInferred type: \`${s.symbol.type}\``:`\`${w.name}\` — NOVIX identifier`}};}
  if(method==='textDocument/definition'||method==='textDocument/references'||method==='textDocument/prepareRename'||method==='textDocument/rename'){
    if(!doc)return method==='textDocument/rename'?{documentChanges:[]}:null;const w=wordAt(doc,params.position);if(!w.name)return null;const resolved=resolveOccurrences(w.name);const decls=resolved.decl?[resolved.decl]:[];const locs=resolved.locations;
    if(method==='textDocument/definition')return decls.length===1?{uri:decls[0].doc.uri,range:range(decls[0].doc,decls[0].symbol.start,decls[0].symbol.end)}:null;
    if(method==='textDocument/references')return locs;
    if(method==='textDocument/prepareRename')return decls.length===1?{range:range(doc,w.start,w.end),placeholder:w.name}:null;
    const newName=params.newName;if(!/^[A-Za-z_]\w*$/.test(newName)||parser.KEYWORDS.has(newName)||decls.length!==1||resolved.ambiguous)return null;
    const changes={};for(const l of locs){(changes[l.uri]||(changes[l.uri]=[])).push({range:l.range,newText:newName});}
    return {changes};
  }
  if(method==='textDocument/inlayHint'){if(!doc)return [];const hints=[];for(const s of doc.model.symbols.filter(x=>x.kind==='variable'&&x.type!=='unknown'))hints.push({position:parser.posAt(doc.model.starts,s.end),label:`: ${s.type}`,kind:1,paddingLeft:true});return hints;}
  return undefined;
}
function processFrame(frame){let msg;try{msg=JSON.parse(frame.toString('utf8'));}catch{return;}if(!msg||msg.jsonrpc!=='2.0')return;try{const result=handle(msg.method,msg.params||{});if(msg.id!==undefined){if(result===undefined)error(msg.id,-32601,`Method not found: ${msg.method}`);else response(msg.id,result);}}catch(e){if(msg.id!==undefined)error(msg.id,-32603,e.message);}}
process.stdin.on('data',chunk=>{input=Buffer.concat([input,chunk]);while(true){const sep=input.indexOf('\r\n\r\n');if(sep<0)break;const header=input.slice(0,sep).toString('ascii');const m=/Content-Length:\s*(\d+)/i.exec(header);if(!m){input=input.slice(sep+4);continue;}const len=Number(m[1]),start=sep+4;if(input.length<start+len)break;const frame=input.slice(start,start+len);input=input.slice(start+len);processFrame(frame);}});
process.stdin.on('end',()=>process.exit(shutdown?0:0));
