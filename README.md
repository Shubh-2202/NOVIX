# NOVIX 2.0.1
**NOVIX** is an interpreted programming language with its own syntax, interpreter, standard library, and Visual Studio Code extension.

## Project Structure

```text
NOVIX/
├── interpreter/
│   ├── novix.py
│   ├── novix_debug_runtime.py
│   ├── main.nvx
│   └── test_novix.py
├── tests/
├── docs/
├── vscode-extension/
│   └── source/
│       ├── package.json
│       ├── extension.js
│       ├── novix_dap.py
│       └── novix-language-support-1.9.1.vsix
├── README.md
└── .gitignore
```

## Features

- Java-like control-flow syntax
- Variables and built-in data types
- Conditional statements and loops
- Functions and return values
- Classes, constructors and inheritance
- Dynamic arrays and array operations
- Built-in string utilities
- Exception handling
- VS Code syntax highlighting and snippets
- Custom source-level debugger

## Installation

### Requirements

- Python 3
- Visual Studio Code
- NOVIX project files

### Run a NOVIX program

Open PowerShell in the `interpreter` directory:

```powershell
python novix.py main.nvx
```

Every NOVIX source file should begin with:

```novix
import novix.stdf
```

## Visual Studio Code Extension

The installable extension is located at:

```text
vscode-extension/source/novix-language-support-1.9.1.vsix
```

Install it using:

1. Open Visual Studio Code.
2. Open Extensions.
3. Select Install from VSIX.
4. Select the NOVIX VSIX file.
5. Reload VS Code.

## Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| Ctrl + F5 | Run NOVIX program |
| Ctrl + Alt + F5 | Start NOVIX debugger |
| F5 | Continue debugging |
| F10 | Step Over |
| Shift + Alt + F | Format document |

## Debugger

NOVIX includes a custom Debug Adapter Protocol implementation.

Verified debugger functionality includes:

- Source breakpoints
- Continue execution
- Step Over
- Local variable inspection
- Call Stack inspection
- Loop debugging
- Function debugging

## Testing

From the NOVIX project root:

```powershell
.\run_all_tests.bat
```

The automated QA suite covers interpreter regression tests, parser and semantic tests, diagnostics, Language Server Protocol integration and Debug Adapter Protocol integration.

## Documentation

The complete language reference is available in the `docs/` directory:

- [Complete Language Reference (Markdown)](docs/NOVIX_Complete_Documentation.md) â€” read directly on GitHub.
- [Complete Documentation Notebook](docs/NOVIX_Complete_Documentation.ipynb) â€” open in Jupyter Notebook or VS Code.

The guide covers NOVIX syntax, data types, operators, arrays and all array methods, strings and string methods, control flow, functions, modules, OOP, advanced OOP, exceptions, CLI usage, and VS Code debugging.
## Project Version

Current Windows runtime / All-in-One installer version: **2.0.1**  
VS Code Marketplace extension version: **1.9.7**
## License

See the LICENSE file for licensing terms.
