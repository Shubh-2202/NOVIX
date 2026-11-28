'use strict';
const assert = require('assert');
const engine = require('./novix_semantic');
const src = `import novix.stdf
class Student {
  name = "Shubh"
  fn greet(person, prefix) {
    value = prefix + person
    out(value)
  }
}
fn add(a, b) { return a + b }
result = add(2, 3)
// add(9, 9)
`;
const model = engine.analyze(src);
assert(model.semantic.some(t => t.type === 'class' && src.slice(t.start,t.start+t.length) === 'Student'));
assert(model.semantic.some(t => t.type === 'function' && src.slice(t.start,t.start+t.length) === 'add'));
assert(model.semantic.some(t => t.type === 'parameter' && src.slice(t.start,t.start+t.length) === 'person'));
assert(model.semantic.some(t => t.type === 'variable' && src.slice(t.start,t.start+t.length) === 'result'));
assert(model.scopes.length >= 2, 'closed class/function blocks should be indexed');
const sigs = engine.getSignatures(src);
assert.deepStrictEqual(sigs.get('add'), ['a','b']);
assert.deepStrictEqual(engine.splitArgs('foo(1, 2), "x,y", [3,4]').map(x => 'foo(1, 2), "x,y", [3,4]'.slice(x[0],x[1]).trim()), ['foo(1, 2)','"x,y"','[3,4]']);
const clean = engine.scan('fn good(x) { // ignoredName\n out("hiddenName") }');
assert(!clean.some(t => t.value === 'ignoredName' || t.value === 'hiddenName'));
console.log('NOVIX Phase 3 semantic tests: 7 assertions passed');
