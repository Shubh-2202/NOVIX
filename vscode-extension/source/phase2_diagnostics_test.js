const Module = require('module');
const originalLoad = Module._load;
class Position { constructor(line, character) { this.line=line; this.character=character; } translate(dl, dc) { return new Position(this.line+dl, this.character+dc); } }
class Range { constructor(start, end) { this.start=start; this.end=end; } }
class Diagnostic { constructor(range, message, severity) { this.range=range; this.message=message; this.severity=severity; } }
const vscode = {
  Position, Range, Diagnostic,
  DiagnosticSeverity: { Error: 0, Warning: 1, Information: 2 },
  SymbolKind: { Class: 4, Interface: 11, Function: 12, Field: 8, Variable: 13 },
};
Module._load = function(request, parent, isMain) { if (request === 'vscode') return vscode; return originalLoad.call(this, request, parent, isMain); };
const { analyze } = require('./extension.js');
Module._load = originalLoad;
function doc(text) { return { getText: () => text, positionAt(offset) { const before=text.slice(0,offset).split('\n'); return new Position(before.length-1,before[before.length-1].length); } }; }
const valid = analyze(doc('import novix.stdf\nfn add(a,b) {\n return a+b\n}\nx = add(1,2)\n'));
if (valid.diagnostics.some(d => d.severity === 0)) throw new Error('valid source reported an error: '+valid.diagnostics.map(d=>d.message).join('; '));
const badNull = analyze(doc('import novix.stdf\nx = null\n'));
if (!badNull.diagnostics.some(d => d.message.includes("does not support the 'null' literal"))) throw new Error('null diagnostic missing');
const badArity = analyze(doc('import novix.stdf\nfn add(a,b) { return a+b }\nx = add(1)\n'));
if (!badArity.diagnostics.some(d => d.message.includes('expects 2 argument(s)'))) throw new Error('arity diagnostic missing');
const delimiter = analyze(doc('import novix.stdf\nfn broken( {\n'));
if (!delimiter.diagnostics.some(d => d.message.includes('Unclosed'))) throw new Error('delimiter diagnostic missing');
console.log('DIAGNOSTICS_TEST=PASS');
console.log('VALID_DIAGNOSTICS=',valid.diagnostics.length,'NULL=',badNull.diagnostics.length,'ARITY=',badArity.diagnostics.length,'DELIMITER=',delimiter.diagnostics.length);

const scoped = analyze(doc('import novix.stdf\nfn first() {\n out(localOnly)\n}\nfn second() {\n localOnly = 7\n}\n'));
if (!scoped.diagnostics.some(d => d.message.includes("Unknown variable 'localOnly'"))) throw new Error('function-local name leaked into another function scope');
const local = analyze(doc('import novix.stdf\nfn calc(value) {\n result = value + 1\n out(result)\n}\n'));
if (local.diagnostics.some(d => d.message.includes("Unknown variable"))) throw new Error('function parameters/local assignments should be visible in their function');
const extensionSource = require('fs').readFileSync(require('path').join(__dirname, 'extension.js'), 'utf8');
if (!extensionSource.includes('for(${1:item} : ${2:items})')) throw new Error('foreach completion does not use NOVIX colon syntax');
if (!extensionSource.includes('references exist in another file')) throw new Error('safe cross-file rename guard missing');
console.log('SCOPE_AND_SNIPPET_TEST=PASS');
