'use strict';

function braceDelta(line) {
  let opens = 0, closes = 0, quote = null, escaped = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i], next = line[i + 1];
    if (quote) {
      if (escaped) escaped = false;
      else if (c === '\\') escaped = true;
      else if (c === quote) quote = null;
      continue;
    }
    if (c === '"' || c === "'") { quote = c; continue; }
    if (c === '/' && next === '/') break;
    if (c === '{') opens++;
    else if (c === '}') closes++;
  }
  return { opens, closes };
}

function formatNovix(source, tabSize = 4, insertSpaces = true) {
  const unit = insertSpaces ? ' '.repeat(Math.max(1, Math.min(8, tabSize))) : '\t';
  const lines = source.replace(/\r\n?/g, '\n').split('\n');
  let depth = 0;
  const output = [];
  for (const original of lines) {
    const trimmed = original.trim();
    if (!trimmed) {
      if (output.length && output[output.length - 1] !== '') output.push('');
      continue;
    }
    const delta = braceDelta(trimmed);
    const leadingClosers = (trimmed.match(/^}+/) || [''])[0].length;
    const lineDepth = Math.max(0, depth - leadingClosers);
    output.push(unit.repeat(lineDepth) + trimmed);
    depth = Math.max(0, depth + delta.opens - delta.closes);
  }
  while (output.length && output[output.length - 1] === '') output.pop();
  return output.join('\n') + (source.endsWith('\n') ? '\n' : '');
}

module.exports = { formatNovix };
