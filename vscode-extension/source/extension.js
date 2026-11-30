const vscode = require("vscode");

// Module-level reference survives extension activation cycles in the same host.
let novixRunnerTerminal;

const KEYWORDS = new Set([
  "import","class","interface","abstract","inherits","implements","fn","return",
  "if","else","while","for","in","break","continue","try","catch","finally",
  "throw","new","static","public","private","protected","true","false",
  "this","super"
]);

const DOCS = {
  fn: "**fn** — Declares a function or class method.",
  class: "**class** — Defines a class containing fields, constructors and methods.",
  interface: "**interface** — Declares method contracts for implementing classes.",
  abstract: "**abstract** — Marks a class or method as abstract.",
  inherits: "**inherits** — Inherits members from a parent class.",
  implements: "**implements** — Declares interfaces implemented by a class.",
  this: "**this** — Refers to the current object.",
  super: "**super** — Accesses the parent constructor or implementation.",
  static: "**static** — Declares a class-level member.",
  public: "**public** — Allows access from outside the class.",
  private: "**private** — Restricts access to the declaring class.",
  protected: "**protected** — Allows access in the class and subclasses.",
  try: "**try** — Starts an exception-handling block.",
  catch: "**catch** — Handles an error raised in a `try` block.",
  finally: "**finally** — Runs after `try`/`catch` for cleanup.",
  throw: "**throw** — Raises a custom exception.",
  return: "**return** — Exits the current function, optionally returning a value.",
  out: "**out(value)** — Prints a value to NOVIX output.",
  import: "**import** — Loads a module. Most NOVIX programs start with `import novix.stdf`."
};

function maskCommentsAndStrings(text) {
  // Keep offsets/newlines intact so diagnostics map to the original document.
  let out = "";
  let quote = null, escaped = false, lineComment = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i], next = text[i + 1];
    if (lineComment) {
      if (ch === "\n") { lineComment = false; out += "\n"; }
      else out += " ";
      continue;
    }
    if (quote) {
      if (ch === "\n") out += "\n"; else out += " ";
      if (escaped) escaped = false;
      else if (ch === "\\") escaped = true;
      else if (ch === quote) quote = null;
      continue;
    }
    if (ch === "/" && next === "/") {
      lineComment = true; out += "  "; i++; continue;
    }
    if (ch === "'" || ch === '"') {
      // NOVIX interpolated strings accept compact and spaced prefixes:
      // f"...", f "...", f'...', and f '...'. Whitespace is optional.
      // Require a token boundary so an identifier ending in `f` is untouched.
      const prefix = text.slice(0, i).match(/(^|[^A-Za-z0-9_])(f\s*)$/);
      if (prefix) {
        const prefixLength = prefix[2].length;
        out = out.slice(0, -prefixLength) + " ".repeat(prefixLength);
      }
      quote = ch; out += " "; continue;
    }
    out += ch;
  }
  return out;
}

function analyze(document) {
  const text = document.getText();
  const masked = maskCommentsAndStrings(text);
  const diagnostics = [];
  const symbols = [];
  const declarations = [];
  const offsetToPosition = offset => document.positionAt(offset);
  const report = (start, end, message, severity = vscode.DiagnosticSeverity.Error) => {
    diagnostics.push(new vscode.Diagnostic(
      new vscode.Range(offsetToPosition(start), offsetToPosition(end)),
      message, severity
    ));
  };

  // Delimiter / block structure checks.
  const stack = [];
  const opening = new Set(["(", "[", "{"]);
  const matching = { ")": "(", "]": "[", "}": "{" };
  for (let i = 0; i < masked.length; i++) {
    const ch = masked[i];
    if (opening.has(ch)) stack.push({ ch, offset: i });
    else if (matching[ch]) {
      const top = stack[stack.length - 1];
      if (!top || top.ch !== matching[ch]) {
        report(i, i + 1, `Unexpected '${ch}'. Check the matching opening delimiter.`);
      } else stack.pop();
    }
  }
  for (const item of stack) {
    const expected = item.ch === "(" ? ")" : item.ch === "[" ? "]" : "}";
    report(item.offset, item.offset + 1, `Unclosed '${item.ch}'. Add '${expected}'.`);
  }

  // Require the standard library import as per current NOVIX program convention.
  if (!/^\s*import\s+novix\.stdf\s*$/m.test(masked)) {
    report(0, Math.min(text.length, 1),
      "NOVIX programs should begin with 'import novix.stdf'.", vscode.DiagnosticSeverity.Warning);
  }

  // Declaration collection: classes, interfaces, named functions and simple assignments.
  const addDeclaration = (name, kind, start, length, detail) => {
    const range = new vscode.Range(offsetToPosition(start), offsetToPosition(start + length));
    symbols.push({ name, kind, range, detail });
    declarations.push({ name, range, start, kind });
  };

  const patterns = [
    { re: /\bclass\s+([A-Za-z_]\w*)/g, kind: vscode.SymbolKind.Class, detail: "class" },
    { re: /\binterface\s+([A-Za-z_]\w*)/g, kind: vscode.SymbolKind.Interface, detail: "interface" },
    { re: /\bfn\s+([A-Za-z_]\w*)\s*\(/g, kind: vscode.SymbolKind.Function, detail: "function" }
  ];
  for (const p of patterns) {
    let m;
    while ((m = p.re.exec(masked))) {
      const start = m.index + m[0].indexOf(m[1]);
      addDeclaration(m[1], p.kind, start, m[1].length, p.detail);
    }
  }

  // Collect class fields, simple variable assignments, and function signatures.
  const knownNames = new Set(declarations.map(d => d.name));

  // Imported module names are valid identifiers in expressions, e.g.
  // `import mymodule` followed by `mymodule.greet()`.
  const importRe = /^\s*import\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*;?\s*$/gm;
  let importMatch;
  while ((importMatch = importRe.exec(masked))) {
    const fullName = importMatch[1];
    // The runtime binds dotted imports under their first component.
    knownNames.add(fullName.split(".")[0]);
  }

  // The current NOVIX runtime does not define a null literal. Catch it early
  // instead of silently treating it as an unresolved identifier at runtime.
  const nullLiteralRe = /\bnull\b/g;
  let nullMatch;
  while ((nullMatch = nullLiteralRe.exec(masked))) {
    report(nullMatch.index, nullMatch.index + nullMatch[0].length,
      "NOVIX does not support the 'null' literal in this runtime. Use a supported value or initialize the variable later.");
  }

  // Warn about imports whose module root appears only in the import itself.
  // This is informational: imports may intentionally be used for side effects.
  const importUseRe = /^\s*import\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*;?\s*$/gm;
  let unusedImport;
  while ((unusedImport = importUseRe.exec(masked))) {
    const root = unusedImport[1].split(".")[0];
    if (root === "novix") continue;
    const rootRe = new RegExp("\\b" + root.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\b", "g");
    const uses = masked.match(rootRe) || [];
    if (uses.length === 1) {
      const start = unusedImport.index + unusedImport[0].indexOf(unusedImport[1]);
      report(start, start + unusedImport[1].length,
        `Imported module '${unusedImport[1]}' is not referenced in this file.`,
        vscode.DiagnosticSeverity.Warning);
    }
  }

  const functionArities = new Map();
  const functionNames = new Set();
  const parameterNames = new Set();

  const countArguments = value => {
    if (!value.trim()) return 0;
    let depth = 0, count = 1, quote = null, escaped = false;
    for (let i = 0; i < value.length; i++) {
      const ch = value[i];
      if (quote) {
        if (escaped) escaped = false;
        else if (ch === "\\") escaped = true;
        else if (ch === quote) quote = null;
        continue;
      }
      if (ch === "'" || ch === '"') { quote = ch; continue; }
      if (ch === "(" || ch === "[" || ch === "{") depth++;
      else if (ch === ")" || ch === "]" || ch === "}") depth--;
      else if (ch === "," && depth === 0) count++;
    }
    return count;
  };

  const fnRe = /\bfn\s+([A-Za-z_]\w*)\s*\(([^)]*)\)/g;
  let fm;
  while ((fm = fnRe.exec(masked))) {
    const fnName = fm[1];
    functionNames.add(fnName);
    if (!functionArities.has(fnName)) functionArities.set(fnName, new Set());
    functionArities.get(fnName).add(countArguments(fm[2]));
    fm[2].split(",").map(x => x.trim()).filter(Boolean).forEach(param => {
      const pm = /^([A-Za-z_]\w*)/.exec(param);
      if (pm) {
        knownNames.add(pm[1]); parameterNames.add(pm[1]);
        const paramOffset = fm.index + fm[0].indexOf(param) + param.indexOf(pm[1]);
        if (!declarations.some(d => d.name === pm[1] && d.start === paramOffset)) {
          addDeclaration(pm[1], vscode.SymbolKind.Variable, paramOffset, pm[1].length, "function parameter");
        }
      }
    });
  }

  // Catch parameters and constructor parameters are names in their local blocks.
  const catchRe = /\bcatch\s*\(\s*([A-Za-z_]\w*)\s*\)/g;
  while ((fm = catchRe.exec(masked))) knownNames.add(fm[1]);
  const ctorRe = /^\s*[A-Z][A-Za-z0-9_]*\s*\(([^)]*)\)\s*\{/gm;
  while ((fm = ctorRe.exec(masked))) {
    fm[1].split(",").map(x => x.trim()).filter(Boolean).forEach(param => {
      const pm = /^([A-Za-z_]\w*)/.exec(param);
      if (pm) knownNames.add(pm[1]);
    });
  }

  // Simple field declarations inside classes.
  const fieldRe = /^\s*(?:(?:public|private|protected|static)\s+)*([A-Za-z_]\w*)\s*=/gm;
  while ((fm = fieldRe.exec(masked))) {
    const name = fm[1];
    knownNames.add(name);
    const pos = fm.index + fm[0].lastIndexOf(name);
    if (!declarations.some(d => d.name === name && d.start === pos)) {
      addDeclaration(name, vscode.SymbolKind.Field, pos, name.length, "field");
    }
  }

  // Foreach loop variables are declarations within the loop body. Register them
  // for the conservative undefined-variable analyzer and editor symbol support.
  // Example: for (number : numbers) { out(number) }
  const foreachRe = /\bfor\s*\(\s*([A-Za-z_]\w*)\s*:\s*([^)]*)\)/g;
  while ((fm = foreachRe.exec(masked))) {
    const name = fm[1];
    const pos = fm.index + fm[0].indexOf(name);
    knownNames.add(name);
    if (!declarations.some(d => d.name === name && d.start === pos)) {
      addDeclaration(name, vscode.SymbolKind.Variable, pos, name.length, "foreach variable");
    }
  }

  // Classic for-loop initializer variables are declarations too.
  // Examples: for (i = 0; i < 10; i = i + 1) and nested loops using j.
  // Register them before expression diagnostics so loop conditions and bodies
  // do not produce false "Unknown variable" warnings.
  const classicForRe = /\bfor\s*\(\s*(?:let\s+|var\s+)?([A-Za-z_]\w*)\s*=/g;
  while ((fm = classicForRe.exec(masked))) {
    const name = fm[1];
    const pos = fm.index + fm[0].lastIndexOf(name);
    knownNames.add(name);
    if (!declarations.some(d => d.name === name && d.start === pos)) {
      addDeclaration(name, vscode.SymbolKind.Variable, pos, name.length, "for-loop variable");
    }
  }

  // Simple variable assignments. Treat these as declarations for editor navigation.
  const assignmentRe = /^\s*(?:public\s+|private\s+|protected\s+|static\s+)*(?:let\s+|var\s+)?([A-Za-z_]\w*)\s*=(?!=)/gm;
  while ((fm = assignmentRe.exec(masked))) {
    const name = fm[1];
    const pos = fm.index + fm[0].indexOf(name);
    knownNames.add(name);
    if (!declarations.some(d => d.name === name && d.start === pos)) {
      addDeclaration(name, vscode.SymbolKind.Variable, pos, name.length, "variable");
    }
  }

  // Validate argument counts for known user-defined functions (including overloads).
  const callRe = /\b([A-Za-z_]\w*)\s*\(/g;
  while ((fm = callRe.exec(masked))) {
    const name = fm[1];
    if (!functionArities.has(name)) continue;
    const before = masked.slice(Math.max(0, fm.index - 8), fm.index);
    if (/\bfn\s*$/.test(before)) continue; // function declaration, not a call
    const open = masked.indexOf("(", fm.index);
    let depth = 0, close = -1;
    for (let i = open; i < masked.length; i++) {
      if (masked[i] === "(") depth++;
      else if (masked[i] === ")" && --depth === 0) { close = i; break; }
    }
    if (close < 0) continue;
    // Use original source for argument counting: masked text blanks string literals,
    // but a string literal is still one argument (e.g. greet("Shubh")).
    // The masked text remains useful above for locating the matching call delimiters.
    const argsText = text.slice(open + 1, close);
    const actual = countArguments(argsText);
    const allowed = functionArities.get(name);
    if (!allowed.has(actual)) {
      const expected = [...allowed].sort((a,b) => a-b).join(" or ");
      report(fm.index, fm.index + name.length,
        `Function '${name}' expects ${expected} argument(s), but received ${actual}.`);
    }
  }

  // Scope-aware, conservative undefined-variable checks in common expression positions.
  // We build simple function ranges and keep parameters/assignments local to their function.
  // This is deliberately not a full parser: complex nested closures are not inferred.
  const functionScopes = [];
  const scopeFnRe = /\bfn\s+[A-Za-z_]\w*\s*\(([^)]*)\)\s*\{/g;
  let scopeMatch;
  while ((scopeMatch = scopeFnRe.exec(masked))) {
    const bodyStart = scopeFnRe.lastIndex;
    let depth = 1, bodyEnd = bodyStart;
    for (; bodyEnd < masked.length && depth; bodyEnd++) {
      if (masked[bodyEnd] === "{") depth++;
      else if (masked[bodyEnd] === "}") depth--;
    }
    const body = masked.slice(bodyStart, Math.max(bodyStart, bodyEnd - 1));
    const localNames = new Set();
    scopeMatch[1].split(",").map(x => x.trim()).filter(Boolean).forEach(param => {
      const pm = /^([A-Za-z_]\w*)/.exec(param); if (pm) localNames.add(pm[1]);
    });
    const localAssign = /^\s*(?:let\s+|var\s+)?([A-Za-z_]\w*)\s*=(?!=)/gm;
    let lm;
    while ((lm = localAssign.exec(body))) localNames.add(lm[1]);
    const localForeach = /\bfor\s*\(\s*([A-Za-z_]\w*)\s*:/g;
    while ((lm = localForeach.exec(body))) localNames.add(lm[1]);
    const localCatch = /\bcatch\s*\(\s*([A-Za-z_]\w*)\s*\)/g;
    while ((lm = localCatch.exec(body))) localNames.add(lm[1]);
    functionScopes.push({ start: scopeMatch.index, end: bodyEnd, localNames });
    scopeFnRe.lastIndex = bodyEnd;
  }

  const globalNames = new Set([...functionNames]);
  for (const name of knownNames) globalNames.add(name);
  // Remove names that are exclusively local declarations from the global pool.
  for (const scope of functionScopes) {
    for (const name of scope.localNames) {
      const hasGlobalDeclaration = declarations.some(d => d.name === name &&
        !functionScopes.some(other => d.start >= other.start && d.start < other.end));
      if (!hasGlobalDeclaration) globalNames.delete(name);
    }
  }

  const expressionLines = masked.split(/\r?\n/);
  let lineOffset = 0;
  const expressionRe = /^\s*(?:out\s*\((.*)\)|return\s+(.+)|(?:if|while)\s*\((.*)\)|([A-Za-z_]\w*)\s*=\s*(.+))\s*;?\s*$/;
  const builtins = new Set(["out","input","print","int","float","str","bool","true","false","this","super"]);
  for (const line of expressionLines) {
    const em = expressionRe.exec(line);
    if (em) {
      const rhs = em[1] ?? em[2] ?? em[3] ?? em[5] ?? "";
      const lhs = em[4];
      const absoluteLine = lineOffset + line.indexOf(line.trim());
      const enclosing = functionScopes.filter(scope => absoluteLine >= scope.start && absoluteLine < scope.end)
        .sort((a,b) => (a.end-a.start) - (b.end-b.start))[0];
      const visibleNames = new Set(globalNames);
      if (enclosing) for (const name of enclosing.localNames) visibleNames.add(name);
      if (lhs && !enclosing) visibleNames.add(lhs);
      const tokenRe = /\b[A-Za-z_]\w*\b/g;
      let tm;
      while ((tm = tokenRe.exec(rhs))) {
        const name = tm[0];
        const absolute = lineOffset + em[0].indexOf(rhs) + tm.index;
        const prev = rhs.slice(0, tm.index);
        const next = rhs.slice(tm.index + name.length);
        if (KEYWORDS.has(name) || builtins.has(name) || visibleNames.has(name) ||
            /^\s*\./.test(next) || /^\s*\(/.test(next) || /^\s*:/.test(next)) continue;
        report(absolute, absolute + name.length,
          `Unknown variable '${name}' in this scope. Declare it before use.`,
          vscode.DiagnosticSeverity.Warning);
      }
    }
    lineOffset += line.length + 1;
  }

  const seen = new Map();
  for (const d of declarations) {
    // Method overloads are legal in NOVIX; duplicate class/interface names are not.
    if (d.kind === vscode.SymbolKind.Class || d.kind === vscode.SymbolKind.Interface) {
      if (seen.has(d.name)) {
        const pos = d.range.start;
        diagnostics.push(new vscode.Diagnostic(
          new vscode.Range(pos, pos.translate(0, d.name.length)),
          `Duplicate declaration '${d.name}'. Rename one of the declarations.`,
          vscode.DiagnosticSeverity.Error
        ));
      } else seen.set(d.name, d);
    }
  }

  // Flag malformed declaration headers without trying to parse full expressions.
  const lines = masked.split(/\r?\n/);
  let offset = 0;
  for (const line of lines) {
    const trimmed = line.trim();
    const invalidClass = /^(?:abstract\s+)?class\s*(?:\{|$)/.test(trimmed);
    const invalidInterface = /^interface\s*(?:\{|$)/.test(trimmed);
    const invalidFn = /\bfn\s*(?:\(|\{|$)/.test(trimmed) && !/\bfn\s+[A-Za-z_]\w*\s*\(/.test(trimmed);
    if (invalidClass) report(offset, offset + line.length, "Expected a class name after 'class'.");
    if (invalidInterface) report(offset, offset + line.length, "Expected an interface name after 'interface'.");
    if (invalidFn) report(offset, offset + line.length, "Expected a function name and parameter list after 'fn'.");
    offset += line.length + 1;
  }

  return { diagnostics, symbols, declarations, text, masked };
}


async function getWorkspaceDocuments() {
  const files = await vscode.workspace.findFiles("**/*.nvx", "**/{.git,node_modules,.vscode}/**", 500);
  const docs = [];
  for (const uri of files) {
    try { docs.push(await vscode.workspace.openTextDocument(uri)); } catch (_) {}
  }
  return docs;
}
function collectWorkspaceDeclarations(document) {
  // Collect navigable declarations from a workspace file while preserving
  // offsets through masked comments/strings. This is intentionally a lightweight
  // NOVIX index, not a replacement for a full parser.
  const source = maskCommentsAndStrings(document.getText());
  const results = [];
  const seen = new Set();
  const add = (name, kind, start) => {
    const key = `${name}:${start}:${kind}`;
    if (seen.has(key)) return;
    seen.add(key);
    const range = new vscode.Range(document.positionAt(start), document.positionAt(start + name.length));
    results.push({ name, kind, uri: document.uri, range,
      containerName: document.uri.fsPath.split(/[\\/]/).pop() });
  };
  const specs = [
    { re: /\bclass\s+([A-Za-z_]\w*)/g, kind: vscode.SymbolKind.Class },
    { re: /\binterface\s+([A-Za-z_]\w*)/g, kind: vscode.SymbolKind.Interface },
    { re: /\bfn\s+([A-Za-z_]\w*)\s*\(/g, kind: vscode.SymbolKind.Function }
  ];
  for (const spec of specs) {
    let match;
    while ((match = spec.re.exec(source))) {
      add(match[1], spec.kind, match.index + match[0].indexOf(match[1]));
    }
  }
  // Workspace-level variables are useful targets for imported module members
  // and cross-file navigation. Keep this conservative: only line-start assigns.
  const assignmentRe = /^\s*(?:(?:public|private|protected|static)\s+)*(?:let\s+|var\s+)?([A-Za-z_]\w*)\s*=(?!=)/gm;
  let match;
  while ((match = assignmentRe.exec(source))) {
    const start = match.index + match[0].lastIndexOf(match[1]);
    add(match[1], vscode.SymbolKind.Variable, start);
  }
  // Imported module roots resolve to their import declaration.
  const importRe = /^\s*import\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*;?\s*$/gm;
  while ((match = importRe.exec(source))) {
    const name = match[1].split('.')[0];
    const start = match.index + match[0].indexOf(match[1]);
    add(name, vscode.SymbolKind.Module, start);
  }
  return results;
}


function getClassMembers(document) {
  const source = maskCommentsAndStrings(document.getText());
  const classes = new Map();
  const classRe = /\bclass\s+([A-Za-z_]\w*)[^\{]*\{/g;
  let match;
  while ((match = classRe.exec(source))) {
    let depth = 1, end = classRe.lastIndex;
    for (; end < source.length && depth; end++) {
      if (source[end] === '{') depth++;
      else if (source[end] === '}') depth--;
    }
    const body = source.slice(classRe.lastIndex, end - 1);
    const members = [];
    const re = /\bfn\s+([A-Za-z_]\w*)\s*\(([^)]*)\)|^\s*(?:(?:public|private|protected|static)\s+)*([A-Za-z_]\w*)\s*=/gm;
    let m;
    while ((m = re.exec(body))) {
      if (m[1]) members.push({name:m[1], kind:'method', params:m[2].trim()});
      else if (m[3] && !KEYWORDS.has(m[3])) members.push({name:m[3], kind:'field'});
    }
    classes.set(match[1], members);
  }
  return classes;
}

function getEnclosingClassName(document, offset) {
  const source = maskCommentsAndStrings(document.getText());
  const classRe = /\bclass\s+([A-Za-z_]\w*)[^\{]*\{/g;
  let match, found = null;
  while ((match = classRe.exec(source))) {
    let depth = 1, end = classRe.lastIndex;
    for (; end < source.length && depth; end++) {
      if (source[end] === '{') depth++;
      else if (source[end] === '}') depth--;
    }
    if (offset >= match.index && offset <= end - 1) found = match[1];
    classRe.lastIndex = end;
  }
  return found;
}

function getObjectClassMap(document, classes) {
  const source = maskCommentsAndStrings(document.getText());
  const result = new Map();
  for (const className of classes.keys()) {
    const escaped = className.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const re = new RegExp('\\b([A-Za-z_]\\w*)\\s*=\\s*' + escaped + '\\s*\\(', 'g');
    let m;
    while ((m = re.exec(source))) result.set(m[1], className);
  }
  return result;
}

function getFunctionSignatures(document) {
  const source = maskCommentsAndStrings(document.getText());
  const result = [];
  const re = /\bfn\s+([A-Za-z_]\w*)\s*\(([^)]*)\)/g;
  let m;
  while ((m = re.exec(source))) {
    const params = m[2].split(',').map(x => x.trim()).filter(Boolean);
    const info = new vscode.SignatureInformation(`${m[1]}(${params.join(', ')})`);
    info.parameters = params.map(x => new vscode.ParameterInformation(x));
    info.documentation = 'User-defined NOVIX function';
    result.push({name:m[1], info});
  }
  for (const [name, params] of Object.entries({out:['value'], input:['prompt'], int:['value'], float:['value'], str:['value'], bool:['value']})) {
    const info = new vscode.SignatureInformation(`${name}(${params.join(', ')})`);
    info.parameters = params.map(x => new vscode.ParameterInformation(x));
    info.documentation = 'NOVIX standard library function';
    result.push({name, info});
  }
  return result;
}


async function offerNovixFileIcons(context) {
  const stateKey = "novix.fileIconThemePrompted";
  if (context.globalState.get(stateKey)) return;

  const workbench = vscode.workspace.getConfiguration("workbench");
  const currentTheme = workbench.get("iconTheme");
  if (currentTheme === "novix-icons") {
    await context.globalState.update(stateKey, true);
    return;
  }

  const choice = await vscode.window.showInformationMessage(
    "Enable NOVIX file icons for .nvx files?",
    "Enable NOVIX Icons",
    "Keep Current Theme"
  );

  if (choice === "Enable NOVIX Icons") {
    try {
      await workbench.update("iconTheme", "novix-icons", vscode.ConfigurationTarget.Global);
      await context.globalState.update(stateKey, true);
      vscode.window.showInformationMessage("NOVIX file icons are now enabled.");
    } catch (error) {
      vscode.window.showErrorMessage(`Could not enable NOVIX file icons: ${error.message}`);
    }
  } else if (choice === "Keep Current Theme") {
    await context.globalState.update(stateKey, true);
  }
}

function activate(context) {
  // Ask once whether to activate the contributed NOVIX file icon theme.
  void offerNovixFileIcons(context);
  // Reattach to an existing Runner terminal instead of creating another one.
  const findRunnerTerminal = () => vscode.window.terminals.find(t => t.name === "NOVIX Runner" && t.exitStatus === undefined);
  novixRunnerTerminal = findRunnerTerminal();
  context.subscriptions.push(vscode.window.onDidCloseTerminal(closed => {
    if (closed === novixRunnerTerminal) novixRunnerTerminal = undefined;
  }));
  const selector = { language: "novix" };
  const semanticEngine = require('./novix_semantic');
  const semanticLegend = new vscode.SemanticTokensLegend(
    ['namespace','class','interface','function','parameter','variable','property','keyword','number','string','operator'],
    ['declaration','readonly','static']
  );
  context.subscriptions.push(
    vscode.languages.registerDocumentSemanticTokensProvider(selector, {
      provideDocumentSemanticTokens(document) {
        const model = semanticEngine.analyze(document.getText());
        const builder = new vscode.SemanticTokensBuilder(semanticLegend);
        const typeIndex = new Map(semanticLegend.tokenTypes.map((x,i)=>[x,i]));
        const modifierIndex = new Map(semanticLegend.tokenModifiers.map((x,i)=>[x,i]));
        for (const token of model.semantic) {
          const pos = model.positionAt(model.starts, token.start);
          let mask = 0;
          for (const mod of token.modifiers) if (modifierIndex.has(mod)) mask |= (1 << modifierIndex.get(mod));
          builder.push(pos.line, pos.character, token.length, typeIndex.get(token.type) ?? typeIndex.get('variable'), mask);
        }
        return builder.build();
      }
    }, semanticLegend),
    vscode.languages.registerDocumentHighlightProvider(selector, {
      provideDocumentHighlights(document, position) {
        const range = document.getWordRangeAtPosition(position, /[A-Za-z_]\w*/);
        if (!range) return [];
        const name = document.getText(range);
        const model = semanticEngine.analyze(document.getText());
        return model.tokens.filter(t => t.type === 'identifier' && t.value === name).map(t => {
          const r = new vscode.Range(document.positionAt(t.start), document.positionAt(t.end));
          const write = model.tokens.some(x => x.start === t.end && x.value === '=');
          return new vscode.DocumentHighlight(r, write ? vscode.DocumentHighlightKind.Write : vscode.DocumentHighlightKind.Read);
        });
      }
    }),
    vscode.languages.registerFoldingRangeProvider(selector, {
      provideFoldingRanges(document) {
        const model = semanticEngine.analyze(document.getText());
        return model.scopes.map(scope => {
          const start = model.positionAt(model.starts, scope.start);
          const end = model.positionAt(model.starts, scope.end);
          return start.line < end.line ? new vscode.FoldingRange(start.line, end.line, vscode.FoldingRangeKind.Region) : null;
        }).filter(Boolean);
      }
    }),
    vscode.languages.registerInlayHintsProvider(selector, {
      provideInlayHints(document, range) {
        const source = document.getText();
        const model = semanticEngine.analyze(source);
        const signatures = semanticEngine.getSignatures(source);
        const hints = [];
        for (let i=0;i<model.tokens.length-1;i++) {
          const token = model.tokens[i], open = model.tokens[i+1];
          if (token.type !== 'identifier' || !open || open.value !== '(' || (model.tokens[i-1] && model.tokens[i-1].value === 'fn')) continue;
          const params = signatures.get(token.value);
          if (!params || !params.length) continue;
          let depth=0, close=-1;
          for(let j=i+1;j<model.tokens.length;j++) { if(model.tokens[j].value==='(') depth++; else if(model.tokens[j].value===')' && --depth===0){close=j;break;} }
          if(close<0) continue;
          const argsSource = source.slice(open.end, model.tokens[close].start);
          const spans = semanticEngine.splitArgs(argsSource);
          spans.forEach((span,index)=>{
            if(index>=params.length) return;
            const raw=argsSource.slice(span[0],span[1]);
            const leading=(raw.match(/^\s*/) || [''])[0].length;
            const offset=open.end+span[0]+leading;
            const pos=document.positionAt(offset);
            if(!range.contains(pos)) return;
            const hint=new vscode.InlayHint(pos, `${params[index]}:`, vscode.InlayHintKind.Parameter);
            hint.paddingRight=true;
            hints.push(hint);
          });
          i=close;
        }
        for (const symbol of model.symbols) {
          if (symbol.kind !== 'variable' || !symbol.type || symbol.type === 'unknown') continue;
          const pos = document.positionAt(symbol.end);
          if (!range.contains(pos)) continue;
          const hint = new vscode.InlayHint(pos, `: ${symbol.type}`, vscode.InlayHintKind.Type);
          hint.paddingLeft = true;
          hints.push(hint);
        }
        return hints;
      }
    }),
    vscode.languages.registerCodeActionsProvider(selector, {
      provideCodeActions(document, range) {
        const source=document.getText();
        if (/^\s*import\s+novix\.stdf\s*$/m.test(source)) return [];
        const action=new vscode.CodeAction("Add required 'import novix.stdf'", vscode.CodeActionKind.QuickFix);
        action.edit=new vscode.WorkspaceEdit();
        action.edit.insert(document.uri, new vscode.Position(0,0), 'import novix.stdf\n');
        action.isPreferred=true;
        return [action];
      }
    })
  );
  const { formatNovix } = require('./novix_formatter');
  const formatterProvider = vscode.languages.registerDocumentFormattingEditProvider(selector, {
    provideDocumentFormattingEdits(document, options) {
      const config = vscode.workspace.getConfiguration('novix.formatter');
      const tabSize = config.get('tabSize', options.tabSize || 4);
      const insertSpaces = config.get('insertSpaces', options.insertSpaces !== false);
      const formatted = formatNovix(document.getText(), tabSize, insertSpaces);
      const fullRange = new vscode.Range(document.positionAt(0), document.positionAt(document.getText().length));
      return [vscode.TextEdit.replace(fullRange, formatted)];
    }
  });
  const formatCommand = vscode.commands.registerCommand('novix.formatDocument', async () => {
    const editor = vscode.window.activeTextEditor;
    if (!editor || editor.document.languageId !== 'novix') {
      vscode.window.showWarningMessage('Open a NOVIX .nvx file first.');
      return;
    }
    await vscode.commands.executeCommand('editor.action.formatDocument');
  });
  context.subscriptions.push(formatterProvider, formatCommand);

  const diagnostics = vscode.languages.createDiagnosticCollection("novix");
  const cache = new Map();
  const get = doc => {
    const key = doc.uri.toString() + ":" + doc.version;
    if (!cache.has(key)) cache.set(key, analyze(doc));
    return cache.get(key);
  };
  const validate = doc => {
    if (doc.languageId !== "novix") return;
    const combined = [...get(doc).diagnostics];
    const parsed = semanticEngine.analyze(doc.getText());
    for (const item of parsed.diagnostics) {
      if (!['duplicate-declaration','unclosed-brace','unmatched-close','unterminated-string'].includes(item.code)) continue;
      const severity = item.severity === 1 ? vscode.DiagnosticSeverity.Error : vscode.DiagnosticSeverity.Warning;
      combined.push(new vscode.Diagnostic(
        new vscode.Range(doc.positionAt(item.start), doc.positionAt(item.end)),
        item.message, severity
      ));
    }
    diagnostics.set(doc.uri, combined);
  };

  vscode.workspace.textDocuments.forEach(validate);
  context.subscriptions.push(
    vscode.workspace.onDidOpenTextDocument(validate),
    vscode.workspace.onDidChangeTextDocument(e => validate(e.document)),
    vscode.workspace.onDidSaveTextDocument(validate),
    vscode.workspace.onDidCloseTextDocument(d => diagnostics.delete(d.uri)),
    diagnostics
  );

  context.subscriptions.push(
    vscode.languages.registerDocumentSymbolProvider(selector, {
      provideDocumentSymbols(doc) {
        return get(doc).symbols.map(s =>
          new vscode.DocumentSymbol(s.name, s.detail, s.kind, s.range, s.range));
      }
    }),
    vscode.languages.registerDefinitionProvider(selector, {
      async provideDefinition(doc, position) {
        const word = doc.getWordRangeAtPosition(position, /[A-Za-z_]\w*/);
        if (!word) return undefined;
        const name = doc.getText(word);
        const offset = doc.offsetAt(position);
        const current = get(doc);
        // Prefer the nearest declaration in the current file. This supports
        // variables, parameters, loop variables, fields, functions and classes.
        const localMatches = current.declarations
          .filter(d => d.name === name)
          .sort((a, b) => Math.abs(a.start - offset) - Math.abs(b.start - offset));
        if (localMatches.length) {
          return new vscode.Location(doc.uri, localMatches[0].range);
        }

        const docs = await getWorkspaceDocuments();
        const candidates = [];
        for (const target of docs) {
          if (target.uri.toString() === doc.uri.toString()) continue;
          for (const item of collectWorkspaceDeclarations(target)) {
            if (item.name === name) candidates.push(item);
          }
        }
        if (!candidates.length) return undefined;

        // Prefer a unique match. If names are duplicated across modules, use
        // the imported module root (e.g. `mymodule.greet`) to narrow the target.
        const linePrefix = doc.lineAt(position.line).text.slice(0, position.character);
        const memberAccess = /([A-Za-z_]\w*)\s*\.\s*$/.exec(linePrefix);
        if (memberAccess) {
          const moduleName = memberAccess[1];
          const importLine = doc.getText().match(new RegExp(`^\\s*import\\s+${moduleName}(?:\\.[A-Za-z_]\\w*)*\\s*;?\\s*$`, 'm'));
          if (importLine) {
            const narrowed = candidates.filter(item => item.uri.fsPath.toLowerCase().includes(moduleName.toLowerCase()));
            if (narrowed.length === 1) return new vscode.Location(narrowed[0].uri, narrowed[0].range);
          }
        }
        // Avoid jumping to an arbitrary declaration when a workspace has
        // multiple unrelated symbols with the same name.
        if (candidates.length === 1) return new vscode.Location(candidates[0].uri, candidates[0].range);
        const sameName = candidates.filter(item => item.name === name);
        if (sameName.length === 1) return new vscode.Location(sameName[0].uri, sameName[0].range);
        return undefined;
      }
    }),
    vscode.languages.registerWorkspaceSymbolProvider({
      async provideWorkspaceSymbols(query) {
        const docs = await getWorkspaceDocuments();
        const result = [];
        for (const target of docs) {
          for (const item of collectWorkspaceDeclarations(target)) {
            if (!query || item.name.toLowerCase().includes(query.toLowerCase())) {
              result.push(new vscode.SymbolInformation(item.name, item.kind, item.containerName,
                new vscode.Location(item.uri, item.range)));
            }
          }
        }
        return result;
      }
    }),
    vscode.languages.registerReferenceProvider(selector, {
      async provideReferences(doc, position) {
        const word = doc.getWordRangeAtPosition(position, /[A-Za-z_]\w*/);
        if (!word) return [];
        const name = doc.getText(word);
        const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        const re = new RegExp("\\b" + escaped + "\\b", "g");
        const docs = await getWorkspaceDocuments();
        if (!docs.some(d => d.uri.toString() === doc.uri.toString())) docs.push(doc);
        const declarationFiles = [];
        for (const target of docs) {
          if (collectWorkspaceDeclarations(target).some(item => item.name === name)) declarationFiles.push(target);
        }
        // If a name is declared in multiple files, global text matching is not
        // semantically safe. Limit results to the current file rather than mix symbols.
        const targets = declarationFiles.length > 1 ? [doc] : docs;
        const result = [];
        for (const target of targets) {
          const text = maskCommentsAndStrings(target.getText());
          let match;
          while ((match = re.exec(text))) {
            result.push(new vscode.Location(target.uri,
              new vscode.Range(target.positionAt(match.index), target.positionAt(match.index + name.length))));
          }
        }
        return result;
      }
    }),
    vscode.languages.registerRenameProvider(selector, {
      async prepareRename(doc, position) {
        const word = doc.getWordRangeAtPosition(position, /[A-Za-z_]\w*/);
        if (!word) throw new Error("Place the cursor on a NOVIX identifier.");
        const name = doc.getText(word);
        const docs = await getWorkspaceDocuments();
        if (!docs.some(d => d.uri.toString() === doc.uri.toString())) docs.push(doc);
        const declarations = [];
        for (const target of docs) {
          for (const item of collectWorkspaceDeclarations(target)) if (item.name === name) declarations.push(item);
        }
        if (declarations.length !== 1) {
          throw new Error(`Cannot safely rename '${name}': found ${declarations.length} matching declarations. Resolve duplicate or ambiguous names first.`);
        }
        return word;
      },
      async provideRenameEdits(doc, position, newName) {
        if (!/^[A-Za-z_]\w*$/.test(newName) || KEYWORDS.has(newName))
          throw new Error("NOVIX names must be valid identifiers and cannot be keywords.");
        const word = doc.getWordRangeAtPosition(position, /[A-Za-z_]\w*/);
        if (!word) throw new Error("Place the cursor on a NOVIX identifier.");
        const oldName = doc.getText(word);
        const docs = await getWorkspaceDocuments();
        if (!docs.some(d => d.uri.toString() === doc.uri.toString())) docs.push(doc);
        const declarations = [];
        for (const target of docs) {
          for (const item of collectWorkspaceDeclarations(target)) if (item.name === oldName) declarations.push(item);
        }
        if (declarations.length !== 1) {
          throw new Error(`Cannot safely rename '${oldName}': found ${declarations.length} matching workspace declarations. Rename was cancelled.`);
        }
        const declaration = declarations[0];
        const declarationDoc = docs.find(target => target.uri.toString() === declaration.uri.toString());
        if (!declarationDoc) throw new Error(`Cannot locate the declaration of '${oldName}'.`);
        const localDecls = analyze(declarationDoc).declarations.filter(item => item.name === oldName);
        if (localDecls.length !== 1) {
          throw new Error(`Cannot safely rename '${oldName}': another same-name declaration exists in this file. Rename was cancelled.`);
        }
        const escaped = oldName.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        const re = new RegExp("\\b" + escaped + "\\b", "g");
        const edit = new vscode.WorkspaceEdit();
        // Until a semantic index can resolve references across files and scopes,
        // refuse cross-file rename instead of risking unrelated symbol edits.
        for (const target of docs) {
          const masked = maskCommentsAndStrings(target.getText());
          if (target.uri.toString() !== declarationDoc.uri.toString() && re.test(masked)) {
            re.lastIndex = 0;
            throw new Error(`Cannot safely rename '${oldName}': references exist in another file. Rename was cancelled to protect unrelated symbols.`);
          }
          re.lastIndex = 0;
        }
        const localText = maskCommentsAndStrings(declarationDoc.getText());
        let match;
        while ((match = re.exec(localText))) {
          edit.replace(declarationDoc.uri, new vscode.Range(declarationDoc.positionAt(match.index),
            declarationDoc.positionAt(match.index + oldName.length)), newName);
        }
        return edit;
      }
    }),
    vscode.languages.registerHoverProvider(selector, {
      provideHover(doc, position) {
        const word = doc.getWordRangeAtPosition(position, /[A-Za-z_]\w*/);
        if (!word) return;
        const name = doc.getText(word);
        let help = DOCS[name];
        if (!help) {
          const source = maskCommentsAndStrings(doc.getText());
          const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
          const re = new RegExp('\\bfn\\s+' + escaped + '\\s*\\(([^)]*)\\)');
          const m = re.exec(source);
          if (m) help = `**${name}(${m[1].trim()})**\n\nUser-defined NOVIX function.`;
          else if (getClassMembers(doc).has(name)) help = `**class ${name}**\n\nNOVIX class and its members.`;
        }
        if (!help) return;
        const md = new vscode.MarkdownString(help);
        md.isTrusted = false;
        return new vscode.Hover(md, word);
      }
    }),
    vscode.languages.registerSignatureHelpProvider(selector, {
      async provideSignatureHelp(doc, position) {
        const text = doc.getText(new vscode.Range(new vscode.Position(0,0), position));
        let depth = 0, open = -1;
        for (let i = text.length - 1; i >= 0; i--) {
          if (text[i] === ')') depth++;
          else if (text[i] === '(') { if (depth === 0) { open = i; break; } depth--; }
        }
        if (open < 0) return;
        const callee = /([A-Za-z_]\w*)\s*$/.exec(text.slice(0, open));
        if (!callee) return;
        const name = callee[1];
        // Index signatures across the workspace so calls to imported module
        // functions receive the same parameter help as local functions.
        const docs = await getWorkspaceDocuments();
        if (!docs.some(d => d.uri.toString() === doc.uri.toString())) docs.push(doc);
        const signatures = [];
        const seen = new Set();
        for (const target of docs) {
          for (const entry of getFunctionSignatures(target).filter(x => x.name === name)) {
            const key = `${entry.name}(${entry.info.parameters.map(p => p.label).join(',')})`;
            if (!seen.has(key)) { seen.add(key); signatures.push(entry); }
          }
        }
        if (!signatures.length) return;
        const help = new vscode.SignatureHelp();
        help.signatures = signatures.map(x => x.info);
        help.activeSignature = 0;
        help.activeParameter = Math.max(0, text.slice(open + 1).split(',').length - 1);
        return help;
      }
    }, '(', ','),
    vscode.languages.registerCompletionItemProvider(selector, {
      async provideCompletionItems(doc, position) {
        const items = [];
        const add = (label, body, detail, kind = vscode.CompletionItemKind.Keyword) => {
          const item = new vscode.CompletionItem(label, kind);
          item.insertText = body.includes("${") ? new vscode.SnippetString(body) : label;
          item.detail = detail;
          item.sortText = `0_${label}`;
          items.push(item);
        };
        const templates = [
          ["class", "class ${1:ClassName} {\n\t$0\n}", "Create a class", vscode.CompletionItemKind.Class],
          ["interface", "interface ${1:InterfaceName} {\n\tfn ${2:method}();\n}", "Declare interface", vscode.CompletionItemKind.Interface],
          ["fn", "fn ${1:functionName}(${2:parameters}) {\n\t$0\n}", "Declare function", vscode.CompletionItemKind.Function],
          ["out", "out(${1:value})", "Print output", vscode.CompletionItemKind.Function],
          ["if", "if(${1:condition}) {\n\t$0\n}", "If block"],
          ["else", "else {\n\t$0\n}", "Else block"],
          ["while", "while(${1:condition}) {\n\t$0\n}", "While loop"],
          ["for", "for(${1:item} : ${2:items}) {\n\t$0\n}", "NOVIX foreach loop"],
          ["try", "try {\n\t$0\n}\ncatch(error) {\n\tout(error)\n}\nfinally {\n\t\n}", "Try/catch/finally"],
          ["throw", "throw ${1:\"Something went wrong\"}", "Throw an exception"],
          ["import", "import ${1:module}", "Import a module", vscode.CompletionItemKind.Module],
          ["novix program", "import novix.stdf\n\n$0", "Starter program", vscode.CompletionItemKind.Snippet],
          ["f-string", "f\"${1:Text} `${2:variable}`\"", "NOVIX interpolated string", vscode.CompletionItemKind.Snippet]
        ];
        for (const args of templates) add(...args);
        for (const keyword of KEYWORDS) add(keyword, keyword, "NOVIX keyword");
        for (const [name, description] of Object.entries({
          out: "Prints a value", input: "Reads user input", int: "Converts to integer",
          float: "Converts to float", str: "Converts to string", bool: "Converts to boolean"
        })) add(name, name, description, vscode.CompletionItemKind.Function);

        // Offer declarations from the current file and other workspace NOVIX files.
        const docs = await getWorkspaceDocuments();
        if (!docs.some(d => d.uri.toString() === doc.uri.toString())) docs.push(doc);
        const seen = new Set([...KEYWORDS]);
        for (const target of docs) {
          const source = maskCommentsAndStrings(target.getText());
          const patterns = [
            [/\bclass\s+([A-Za-z_]\w*)/g, vscode.CompletionItemKind.Class, "NOVIX class"],
            [/\binterface\s+([A-Za-z_]\w*)/g, vscode.CompletionItemKind.Interface, "NOVIX interface"],
            [/\bfn\s+([A-Za-z_]\w*)\s*\(/g, vscode.CompletionItemKind.Function, "NOVIX function"],
            [/^\s*(?:public\s+|private\s+|protected\s+|static\s+)*(?:let\s+|var\s+)?([A-Za-z_]\w*)\s*=(?!=)/gm, vscode.CompletionItemKind.Variable, "NOVIX variable"]
          ];
          for (const [re, kind, detail] of patterns) {
            let match;
            while ((match = re.exec(source))) {
              const name = match[1];
              if (!seen.has(name)) { add(name, name, detail, kind); seen.add(name); }
            }
          }
          const imports = /^\s*import\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*;?\s*$/gm;
          let match;
          while ((match = imports.exec(source))) {
            const name = match[1].split(".")[0];
            if (!seen.has(name)) { add(name, name, "Imported NOVIX module", vscode.CompletionItemKind.Module); seen.add(name); }
          }
        }
        // Context-aware import completion: suggest workspace modules by file path.
        const linePrefix = doc.lineAt(position.line).text.slice(0, position.character);
        const importContext = /^\s*import\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)?$/.exec(linePrefix);
        if (importContext) {
          const moduleFiles = await vscode.workspace.findFiles("**/*.nvx", "**/{.git,node_modules,.vscode}/**", 500);
          const typed = importContext[1] || "";
          for (const uri of moduleFiles) {
            const rel = vscode.workspace.asRelativePath(uri, false).replace(/\\/g, "/").replace(/\.nvx$/i, "");
            const moduleName = rel.replace(/\//g, ".");
            if (!moduleName || moduleName === "main" || !moduleName.startsWith(typed)) continue;
            const item = new vscode.CompletionItem(moduleName, vscode.CompletionItemKind.Module);
            item.detail = "NOVIX workspace module";
            item.insertText = moduleName;
            item.sortText = `0_${moduleName}`;
            items.push(item);
          }
          const std = new vscode.CompletionItem("novix.stdf", vscode.CompletionItemKind.Module);
          std.detail = "NOVIX standard library";
          std.insertText = "novix.stdf";
          std.sortText = "0_novix.stdf";
          items.push(std);
        }

        // Resolve class members across the open workspace, including imported classes.
        const classIndex = new Map();
        for (const target of docs) {
          for (const [className, members] of getClassMembers(target)) {
            if (!classIndex.has(className)) classIndex.set(className, members);
          }
        }
        const sourceBeforeCursor = doc.getText(new vscode.Range(new vscode.Position(0, 0), position));
        const maskedBeforeCursor = maskCommentsAndStrings(sourceBeforeCursor);
        const access = /([A-Za-z_]\w*)\.([A-Za-z_]\w*)?$/.exec(linePrefix);
        const thisClass = getEnclosingClassName(doc, doc.offsetAt(position));
        let targetClass = null, memberPrefix = "";
        if (access) {
          memberPrefix = access[2] || "";
          targetClass = access[1] === "this" ? thisClass : getObjectClassMap(doc, new Map(classIndex)).get(access[1]);
          // If the object was created from a class in another workspace file,
          // infer its declared type from all indexed source documents.
          if (!targetClass && access[1] !== "this") {
            for (const target of docs) {
              const map = getObjectClassMap(target, new Map(classIndex));
              if (map.has(access[1])) { targetClass = map.get(access[1]); break; }
            }
          }
        }
        if (targetClass && classIndex.has(targetClass)) {
          const memberRange = doc.getWordRangeAtPosition(position, /[A-Za-z_]\w*/);
          for (const member of classIndex.get(targetClass)) {
            if (member.name.startsWith(memberPrefix)) {
              const kind = member.kind === 'method' ? vscode.CompletionItemKind.Method : vscode.CompletionItemKind.Field;
              const item = new vscode.CompletionItem(member.name, kind);
              item.detail = `${targetClass} ${member.kind}${member.params ? ` (${member.params})` : ""}`;
              item.insertText = member.kind === 'method' ? new vscode.SnippetString(`${member.name}($0)`) : member.name;
              item.sortText = `0_${member.name}`;
              if (memberRange) item.range = memberRange;
              items.push(item);
            }
          }
        }

        // Built-in NOVIX collection and string methods. Infer the receiver type
        // from its most recent simple assignment or an explicit type annotation.
        if (access) {
          const receiver = access[1];
          const receiverPrefix = access[2] || "";
          const escapedReceiver = receiver.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
          const currentSource = doc.getText();
          const assignmentRe = new RegExp(
            "(?:^|\\n)\\s*(?:let\\s+|var\\s+)?" + escapedReceiver +
            "\\s*(?::\\s*([A-Za-z_]\\w*))?\\s*=(?!=)\\s*([^\\n;]+)", "gm"
          );
          // Preserve the last explicit type annotation even when the variable
          // is subsequently reassigned through one of its own methods:
          //   s : string = 'hello'
          //   s = s.trim()
          // The latter must not erase the known string type.
          let assignment, lastAssignment = null, declaredType = "";
          const cursorOffset = doc.offsetAt(position);
          while ((assignment = assignmentRe.exec(currentSource))) {
            if (assignment.index >= cursorOffset) break;
            lastAssignment = assignment;
            const annotation = (assignment[1] || "").toLowerCase();
            if (annotation) declaredType = annotation;
          }

          let receiverType = declaredType || lastAssignment?.[1]?.toLowerCase() || "";
          const initializer = lastAssignment?.[2]?.trim() || "";
          if (!receiverType) {
            if (initializer.startsWith("[")) receiverType = "array";
            else if (/^['"`]/.test(initializer)) receiverType = "string";
            else if (/^-?\d+(?:\.\d+)?$/.test(initializer)) receiverType = "number";
          }
          if (["str", "text", "char[]"].includes(receiverType)) receiverType = "string";

          const methodGroups = {
            array: [
              ["length", "Returns the number of elements", ""],
              ["sum", "Returns the sum of numeric elements", ""],
              ["average", "Returns the average of numeric elements", ""],
              ["max", "Returns the largest element", ""],
              ["min", "Returns the smallest element", ""],
              ["sort", "Sorts the array in place", ""],
              ["reverse", "Reverses the array in place", ""],
              ["unique", "Returns unique elements in first-occurrence order", ""],
              ["count", "Counts occurrences of a value", "value"],
              ["contains", "Checks whether a value exists", "value"],
              ["push", "Adds a value to the end of the array", "value"],
              ["pop", "Removes and returns the last element", ""],
              ["insert", "Inserts a value at an index", "index, value"],
              ["remove", "Removes an element at an index", "index"],
              ["clear", "Removes all elements", ""]
            ],
            string: [
              ["uppercase", "Converts text to uppercase", ""],
              ["lowercase", "Converts text to lowercase", ""],
              ["trim", "Removes surrounding whitespace", ""],
              ["trimStart", "Removes leading whitespace", ""],
              ["trimEnd", "Removes trailing whitespace", ""],
              ["substring", "Extracts part of a string", "start, end"],
              ["replace", "Replaces matching text", "old, new"],
              ["split", "Splits text into an array", "separator"],
              ["join", "Joins string elements", "array"],
              ["repeat", "Repeats text", "count"],
              ["reverse", "Returns the reversed string", ""],
              ["padStart", "Pads the beginning of a string", "length, fill"],
              ["padEnd", "Pads the end of a string", "length, fill"],
              ["contains", "Checks whether text is present", "text"],
              ["count", "Counts occurrences of text", "text"],
              ["startsWith", "Checks the beginning of a string", "text"],
              ["endsWith", "Checks the ending of a string", "text"],
              ["indexOf", "Finds the first position of text", "text"],
              ["lastIndexOf", "Finds the last position of text", "text"],
              ["charAt", "Returns the character at an index", "index"],
              ["isEmpty", "Checks whether the string is empty", ""],
              ["toInt", "Converts the string to an integer", ""],
              ["toDouble", "Converts the string to a decimal number", ""],
              ["capitalize", "Capitalizes the first character", ""],
              ["isDigit", "Checks whether all characters are digits", ""],
              ["isAlpha", "Checks whether all characters are letters", ""],
              ["isNumeric", "Checks whether the string is numeric", ""]
            ]
          };

          const methods = methodGroups[receiverType] || [];
          for (const [name, description, params] of methods) {
            if (!name.startsWith(receiverPrefix)) continue;
            const item = new vscode.CompletionItem(name, vscode.CompletionItemKind.Method);
            item.detail = `NOVIX ${receiverType} method`;
            item.documentation = new vscode.MarkdownString(description);
            const snippetArgs = params
              ? params.split(", ").map((label, index) => "$" + "{" + (index + 1) + ":" + label + "}").join(", ")
              : "";
            item.insertText = new vscode.SnippetString(`${name}(${snippetArgs})`);
            item.sortText = `0_${name}`;
            items.push(item);
          }
        }

        // Offer parameter names as completion hints inside a function body.
        // This is intentionally conservative: only parameters of the nearest
        // enclosing function are suggested, not every parameter in the file.
        const fnRe = /\bfn\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*\{/g;
        let fnMatch, activeFn = null;
        while ((fnMatch = fnRe.exec(maskedBeforeCursor))) {
          const bodyStart = fnRe.lastIndex;
          let depth = 1, end = bodyStart;
          for (; end < maskedBeforeCursor.length && depth; end++) {
            if (maskedBeforeCursor[end] === "{") depth++;
            else if (maskedBeforeCursor[end] === "}") depth--;
          }
          if (doc.offsetAt(position) >= bodyStart && doc.offsetAt(position) <= end - 1) {
            activeFn = fnMatch;
          }
        }
        if (activeFn) {
          for (const raw of activeFn[2].split(",")) {
            const param = /^\s*([A-Za-z_]\w*)/.exec(raw);
            if (!param || seen.has(param[1])) continue;
            const item = new vscode.CompletionItem(param[1], vscode.CompletionItemKind.Variable);
            item.detail = `Parameter of ${activeFn[1]}`;
            item.sortText = `0_${param[1]}`;
            items.push(item);
            seen.add(param[1]);
          }
        }
        return items;
      }
    }, ..."abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_".split(""), ".")
  );

  // NOVIX Code Runner: run the active .nvx file in an integrated terminal.
  const runCommand = vscode.commands.registerCommand('novix.runCurrentFile', async () => {
    const editor = vscode.window.activeTextEditor;
    if (!editor || editor.document.languageId !== 'novix' || !editor.document.fileName.toLowerCase().endsWith('.nvx')) {
      vscode.window.showWarningMessage('Open a NOVIX .nvx file first.');
      return;
    }
    await editor.document.save();
    const path = require('path');
    const config = vscode.workspace.getConfiguration('novix');
    const runtimePath = config.get('runtimePath', 'novix');
    // Use the standalone NOVIX CLI installed by the All-in-One installer.
    // Normal Run no longer requires a system Python installation.
    const sourceDirectory = path.dirname(editor.document.uri.fsPath);

    // Reuse the same named terminal even if the extension was reactivated.
    const existingRunner = findRunnerTerminal();
    if (existingRunner) {
      novixRunnerTerminal = existingRunner;
    } else if (!novixRunnerTerminal || novixRunnerTerminal.exitStatus !== undefined) {
      novixRunnerTerminal = vscode.window.createTerminal({
        name: 'NOVIX Runner',
        cwd: sourceDirectory
      });
    }
    novixRunnerTerminal.show(true);

    // Keep the integrated terminal clean: invoke the configured runtime directly.
    // PowerShell resolves `novix` from PATH, or accepts an absolute runtimePath.
    const psQuote = value => "'" + String(value).replace(/'/g, "''") + "'";
    novixRunnerTerminal.sendText(
      `Set-Location -LiteralPath ${psQuote(sourceDirectory)}; & ${psQuote(runtimePath)} ${psQuote(editor.document.uri.fsPath)}`
    );
  });
  context.subscriptions.push(runCommand);


  // Register launch-configuration resolution separately from the DAP factory.
  const debugProvider = {
    resolveDebugConfiguration(folder, config) {
      if (!config.type) config.type = 'novix';
      if (!config.request) config.request = 'launch';
      if (!config.name) config.name = 'Debug NOVIX';
      if (!config.program) {
        const editor = vscode.window.activeTextEditor;
        if (editor && editor.document.languageId === 'novix') {
          config.program = editor.document.uri.fsPath;
        }
      }
      if (!config.program) {
        vscode.window.showErrorMessage('Open a NOVIX .nvx file before starting the debugger.');
        return undefined;
      }
      return config;
    }
  };

  // The debug adapter is shipped as a self-contained Windows executable.
  // This keeps debugging independent of a system Python installation.
  const debugAdapterFactory = {
    createDebugAdapterDescriptor(session) {
      const path = require('path');
      const fs = require('fs');
      const config = vscode.workspace.getConfiguration('novix');
      const configuredAdapter = config.get('debugAdapterPath', '');
      const bundledAdapter = path.join(__dirname, 'bin', 'win32-x64', 'novix-debug.exe');
      const adapter = configuredAdapter
        ? (path.isAbsolute(configuredAdapter)
            ? configuredAdapter
            : path.resolve(vscode.workspace.workspaceFolders?.[0]?.uri.fsPath || __dirname, configuredAdapter))
        : bundledAdapter;

      if (!fs.existsSync(adapter)) {
        const message = configuredAdapter
          ? `NOVIX debugger executable was not found at '${adapter}'. Reinstall NOVIX Language Support or correct novix.debugAdapterPath.`
          : `Bundled NOVIX debugger is missing: '${bundledAdapter}'. Reinstall NOVIX Language Support.`;
        vscode.window.showErrorMessage(message);
        return undefined;
      }

      const cwd = path.dirname(session.configuration.program);
      return new vscode.DebugAdapterExecutable(adapter, [], { cwd });
    }
  };

  context.subscriptions.push(
    vscode.debug.registerDebugConfigurationProvider('novix', debugProvider),
    vscode.debug.registerDebugAdapterDescriptorFactory('novix', debugAdapterFactory)
  );

  const debugCommand = vscode.commands.registerCommand('novix.debugCurrentFile', async () => {
    const editor = vscode.window.activeTextEditor;
    if (!editor || editor.document.languageId !== 'novix' || !editor.document.fileName.toLowerCase().endsWith('.nvx')) {
      vscode.window.showWarningMessage('Open a NOVIX .nvx file first.');
      return;
    }
    await editor.document.save();
    const folder = vscode.workspace.getWorkspaceFolder(editor.document.uri);
    await vscode.debug.startDebugging(folder, {
      type: 'novix', request: 'launch', name: 'Debug NOVIX', program: editor.document.uri.fsPath
    });
  });
  context.subscriptions.push(debugCommand);

}


function deactivate() {}
module.exports = { activate, deactivate, analyze, maskCommentsAndStrings };
