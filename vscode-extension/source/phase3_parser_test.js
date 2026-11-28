'use strict';
const assert=require('assert');const p=require('./novix_parser');
const src=`import novix.stdf
class Student {
 name = "Shubh"
 fn greet(person, prefix) {
   count = 42
   if (true) { inner = 1.5 }
   out(prefix + person)
 }
}
fn add(a,b) { return a+b }
add(1,2)
`;
const m=p.analyze(src);
assert(m.symbols.some(s=>s.name==='Student'&&s.kind==='class'));
assert(m.symbols.some(s=>s.name==='greet'&&s.kind==='fn'));
assert(m.symbols.some(s=>s.name==='person'&&s.kind==='parameter'));
assert.equal(m.semantic.filter(t=>t.start===src.indexOf('person')).length,1,'parameter semantic token must not overlap');
assert(m.symbols.some(s=>s.name==='count'&&s.type==='int'));
assert(m.symbols.some(s=>s.name==='inner'&&s.type==='float'));
assert(m.scopes.length>=3);
assert.equal(p.analyze('fn x() {').diagnostics.some(d=>d.code==='unclosed-brace'),true);
assert.equal(p.analyze('fn x() { } }').diagnostics.some(d=>d.code==='unmatched-close'),true);
assert.equal(p.analyze('x = 1\nx = 2').diagnostics.some(d=>d.code==='duplicate-declaration'),true);
assert.deepEqual(p.visibleSymbols(p.analyze('fn f(a) { b=1\n a+b\n}'),17).sort(),['a','b','f']);
console.log('NOVIX parser/semantic tests: 10 assertions passed');
