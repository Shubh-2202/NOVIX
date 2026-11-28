'use strict';

const KEYWORDS = new Set(['import','class','interface','abstract','inherits','implements','fn','return','if','else','while','for','in','break','continue','try','catch','finally','throw','new','static','public','private','protected','true','false','this','super','switch','case','default','do']);
const BUILTINS = new Set(['out','input','int','float','double','long','char','byte','str','bool','len','range','print']);

function tokenize(source) {
  const tokens=[]; let i=0;
  const add=(kind,start,end,value=source.slice(start,end))=>tokens.push({kind,start,end,value});
  while(i<source.length){
    const c=source[i],n=source[i+1];
    if(/\s/.test(c)){i++;continue;}
    if(c==='/'&&n==='/'){while(i<source.length&&source[i]!=='\n')i++;continue;}
    if(c==='#'){while(i<source.length&&source[i]!=='\n')i++;continue;}
    if(c==='"'||c==="'"||c==='`'){
      const start=i++,q=c; let closed=false;
      while(i<source.length){if(source[i]==='\\'){i+=2;continue;}if(source[i]===q){i++;closed=true;break;}i++;}
      add('string',start,Math.min(i,source.length)); if(!closed)add('error',start,Math.min(start+1,source.length),'unterminated string'); continue;
    }
    if(/[A-Za-z_]/.test(c)){const s=i++;while(i<source.length&&/[A-Za-z0-9_]/.test(source[i]))i++;const v=source.slice(s,i);add(KEYWORDS.has(v)?'keyword':BUILTINS.has(v)?'builtin':'identifier',s,i,v);continue;}
    if(/\d/.test(c)){const s=i++;while(i<source.length&&/[0-9A-Fa-f_xX.]/.test(source[i]))i++;add('number',s,i);continue;}
    if('(){}[],:.;'.includes(c)){add('punctuation',i,i+1);i++;continue;}
    if('+-*/%=!<>|&'.includes(c)){const s=i++;if(i<source.length&&['=','|','&'].includes(source[i]))i++;add('operator',s,i);continue;}
    add('operator',i,i+1);i++;
  }
  return tokens;
}
function lineStarts(source){const a=[0];for(let i=0;i<source.length;i++)if(source[i]==='\n')a.push(i+1);return a;}
function posAt(starts,offset){let lo=0,hi=starts.length;while(lo+1<hi){const m=(lo+hi)>>1;if(starts[m]<=offset)lo=m;else hi=m;}return {line:lo,character:offset-starts[lo]};}
function inferType(source, token){
  const tail=source.slice(token.end).match(/^\s*=\s*([^\n;]+)/);if(!tail)return 'unknown';const v=tail[1].trim();
  if(/^['"`]/.test(v))return 'string';if(/^(true|false)\b/.test(v))return 'bool';if(/^\[/.test(v))return 'array';if(/^\d+\.\d+/.test(v))return 'float';if(/^\d+\b/.test(v))return 'int';if(/^new\s+([A-Za-z_]\w*)/.test(v))return v.match(/^new\s+([A-Za-z_]\w*)/)[1];if(/^\[\s*\]/.test(v))return 'array';return 'unknown';
}
function analyze(source){
  const tokens=tokenize(source),starts=lineStarts(source),symbols=[],diagnostics=[],folds=[],semantic=[];
  const stack=[],scopeAt=new Array(tokens.length); let currentScope=0; const scopes=[{id:0,parent:null,start:0,end:source.length,kind:'global',symbols:[]}];
  const declWords=new Set(['class','interface','fn']);
  const addDiag=(code,message,start,end,severity=2)=>diagnostics.push({code,message,start,end,severity});
  for(let i=0;i<tokens.length;i++){
    const t=tokens[i],prev=tokens[i-1],next=tokens[i+1];
    if(t.value==='{') {const id=scopes.length;scopes.push({id,parent:currentScope,start:t.start,end:source.length,kind:prev&&prev.value===')'?'function-or-block':'block',symbols:[]});stack.push({token:i,scope:currentScope,newScope:id});currentScope=id;}
    scopeAt[i]=currentScope;
    if(t.value==='}') {if(!stack.length)addDiag('unmatched-close','Unmatched closing brace',t.start,t.end);else{const frame=stack.pop();scopes[frame.newScope].end=t.end;folds.push({start:scopes[frame.newScope].start,end:t.end});currentScope=frame.scope;}}
    if(t.kind==='error')addDiag('unterminated-string',t.value,t.start,t.end,1);
    if(t.kind==='identifier'){
      let kind=null;
      if(prev&&declWords.has(prev.value))kind=prev.value;
      else if(next&&next.value==='='&&!(tokens[i+2]&&tokens[i+2].value==='='))kind='variable';
      else if(prev&&prev.value==='('&&i>=2&&tokens[i-2].value==='fn')kind='parameter';
      if(kind){const sym={name:t.value,kind,start:t.start,end:t.end,scope:currentScope,type:kind==='variable'?inferType(source,t):kind};symbols.push(sym);scopes[currentScope].symbols.push(sym);semantic.push({start:t.start,length:t.end-t.start,type:kind});}
      else if(prev&&prev.value==='.')semantic.push({start:t.start,length:t.end-t.start,type:'property'});
      else semantic.push({start:t.start,length:t.end-t.start,type:'variable'});
    } else if(t.kind==='keyword'||t.kind==='builtin'||t.kind==='number'||t.kind==='string'||t.kind==='operator') semantic.push({start:t.start,length:t.end-t.start,type:t.kind==='builtin'?'function':t.kind});
  }
  for(const f of stack)addDiag('unclosed-brace','Unclosed opening brace',scopes[f.newScope].start,scopes[f.newScope].start+1,1);
  const pairs={'(':')','[':']','{':'}'},open=[];
  for(const t of tokens){if(pairs[t.value])open.push(t);else if(Object.values(pairs).includes(t.value)){const last=open.pop();if(!last||pairs[last.value]!==t.value)addDiag('unmatched-delimiter',`Unmatched '${t.value}'`,t.start,t.end);}}
  for(const t of open)if(t.value!=='{')addDiag('unclosed-delimiter',`Unclosed '${t.value}'`,t.start,t.end,1);
  // Collect function parameters and bind them to the function body's lexical scope.
  for (let i=0;i<tokens.length;i++) {
    if (tokens[i].value !== 'fn' || !tokens[i+1] || tokens[i+1].kind !== 'identifier') continue;
    let open=i+2; while(open<tokens.length && tokens[open].value!=='(' && tokens[open].value!=='{') open++;
    if (!tokens[open] || tokens[open].value!=='(') continue;
    let depth=0, close=-1;
    for(let j=open;j<tokens.length;j++){if(tokens[j].value==='(')depth++;else if(tokens[j].value===')'&&--depth===0){close=j;break;}}
    if(close<0) continue;
    let body=close+1; while(body<tokens.length && tokens[body].value!=='{') body++;
    const bodyScope=body<tokens.length ? scopes.findIndex(x=>x.start===tokens[body].start) : 0;
    let expectName=true;
    for(let j=open+1;j<close;j++){const t=tokens[j];if(t.value===','){expectName=true;continue;}if(expectName&&t.kind==='identifier'){const sym={name:t.value,kind:'parameter',start:t.start,end:t.end,scope:bodyScope>0?bodyScope:0,type:'parameter'};symbols.push(sym);scopes[sym.scope].symbols.push(sym);semantic.push({start:t.start,length:t.end-t.start,type:'parameter'});expectName=false;}}
  }
  const parameterOffsets = new Set(symbols.filter(s=>s.kind==='parameter').map(s=>s.start));
  for (const offset of parameterOffsets) { const hits=[]; for(let i=0;i<semantic.length;i++) if(semantic[i].start===offset) hits.push(i); if(hits.length){semantic[hits[0]].type='parameter'; for(let j=hits.length-1;j>=1;j--) semantic.splice(hits[j],1);} }
  // Duplicate declarations in the same lexical scope.
  const seen=new Map();for(const s of symbols){const k=s.scope+':'+s.name;if(seen.has(k))addDiag('duplicate-declaration',`Duplicate declaration '${s.name}' in the same scope`,s.start,s.end,2);else seen.set(k,s);}
  // Simple unresolved identifier diagnostics: only report call targets that look user-defined and are not built-ins/keywords/member calls.
  const declared=new Set(symbols.map(s=>s.name));
  for(let i=0;i<tokens.length;i++){const t=tokens[i],p=tokens[i-1],n=tokens[i+1];if(t.kind==='identifier'&&n&&n.value==='('&&!(p&&p.value==='.')&&!declared.has(t.value)&&!BUILTINS.has(t.value)&&!KEYWORDS.has(t.value)&&!['if','while','for','switch'].includes(t.value)){
      if(!/^[A-Z]/.test(t.value))addDiag('unresolved-call',`Function '${t.value}' is not declared in this file`,t.start,t.end,3);
    }}
  return {tokens,symbols,scopes,semantic,diagnostics,folds,starts,positionAt:posAt,scopeAt};
}
function visibleSymbols(model,offset){const p=posAt(model.starts,offset);const index=model.tokens.findIndex(t=>t.start>=offset);const scope=index<0?0:(model.scopeAt[index]||0);const ids=new Set();let s=scope;while(s!==null&&s!==undefined){for(const x of model.scopes[s].symbols)ids.add(x.name);s=model.scopes[s].parent;}return [...ids];}
module.exports={KEYWORDS,BUILTINS,tokenize,analyze,inferType,visibleSymbols,lineStarts,posAt};
