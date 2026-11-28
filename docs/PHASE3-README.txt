NOVIX Phase 3 — v1.8.0

This release completes the planned Phase 3 foundation-to-LSP milestones in a dependency-free implementation.

EDITOR / SEMANTIC ENGINE
- Tokenizer and structural parser/index.
- Lexical scope tree with function parameters and nested blocks.
- Duplicate declaration, delimiter and unterminated string diagnostics.
- Conservative literal type inference: int, float, bool, string, array and `new Class`.
- Semantic tokens, document highlights, folding, parameter/type inlay hints and import quick fix.

STANDALONE LANGUAGE SERVER
File: novix-language-server.js
Transport: JSON-RPC 2.0 over stdio using Content-Length framing.
Implemented requests/notifications:
- initialize / initialized / shutdown / exit
- textDocument/didOpen, didChange, didClose
- textDocument/publishDiagnostics
- completion, hover, definition, references, prepareRename, rename
- documentSymbol, workspace/symbol
- semanticTokens/full, inlayHint
Workspace indexing scans up to 500 .nvx files and skips node_modules, .git, .vscode and __pycache__.

RUN THE SERVER
From this folder:
  node novix-language-server.js
It waits for an LSP client on stdin/stdout. Do not run it as a normal interactive CLI. An LSP-capable editor/client must launch it as a stdio language server.

TESTS
  node --check extension.js
  node --check novix_parser.js
  node --check novix_semantic.js
  node --check novix-language-server.js
  node phase3_semantic_test.js
  node phase3_parser_test.js
  python lsp_integration_test.py
  node phase2_diagnostics_test.js
  python dap_stack_test.py
  python dap_integration_test.py

LIMITATIONS
This is a practical parser/index and LSP implementation, not a complete formal NOVIX grammar or full compiler type checker. Inference is literal-based; ambiguous rename is refused. VS Code extension providers are included, and the standalone LSP can be used by an LSP-capable client; this package does not bundle vscode-languageclient or auto-connect the extension to its own server. Manual VS Code UI testing remains environment-dependent.
