'use strict';
const parser = require('./novix_parser');
function analyze(source) {
  const model = parser.analyze(source);
  const tokens = model.tokens.map(t => ({...t, type: t.kind === 'identifier' ? 'identifier' : t.kind}));
  const kindMap = { fn: 'function', class: 'class', interface: 'interface', parameter: 'parameter', variable: 'variable' };
  model.semantic = model.semantic.map(t => ({...t, type: kindMap[t.type] || t.type, modifiers: model.symbols.some(s => s.start === t.start) ? ['declaration'] : []}));
  const declarations = model.symbols.map(s => ({name:s.name,kind:s.kind,start:s.start,length:s.end-s.start,detail:s.type,scope:s.scope}));
  const scopes = model.scopes.slice(1).map(s => ({start:s.start,end:s.end}));
  return {...model,tokens,declarations,scopes};
}
function getSignatures(source) {
  const tokens=parser.tokenize(source), out=new Map();
  for(let i=0;i<tokens.length;i++) if(tokens[i].value==='fn'&&tokens[i+1]&&tokens[i+1].kind==='identifier'){
    const name=tokens[i+1].value;let j=i+2;while(j<tokens.length&&tokens[j].value!=='('&&tokens[j].value!=='{')j++;if(tokens[j]?.value!=='(')continue;
    let d=0,params=[];for(let k=j+1;k<tokens.length;k++){if(tokens[k].value==='(')d++;else if(tokens[k].value===')'){if(d===0)break;d--;}else if(d===0&&tokens[k].kind==='identifier'&&(k===j+1||tokens[k-1].value===','))params.push(tokens[k].value);}
    if(!out.has(name))out.set(name,params);
  }
  return out;
}
function splitArgs(text){const spans=[];let depth=0,q=null,esc=false,start=0;for(let i=0;i<text.length;i++){const c=text[i];if(q){if(esc)esc=false;else if(c==='\\')esc=true;else if(c===q)q=null;continue;}if(c==='"'||c==="'"||c==='`'){q=c;continue;}if('([{'.includes(c))depth++;else if(')]}'.includes(c))depth--;else if(c===','&&depth===0){spans.push([start,i]);start=i+1;}}if(text.trim()||start>0)spans.push([start,text.length]);return spans;}
function scan(source){return parser.tokenize(source).map(t=>({...t,type:t.kind}));}
module.exports={...parser,scan,analyze,getSignatures,splitArgs};
