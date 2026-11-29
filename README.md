# NOVIX 2.0.2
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
│       └── novix-language-support-1.10.0.vsix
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
- Custom source-level debugger (bundled; no system Python required)
- Standalone Windows runtime and Python-independent VS Code Run/Debug
- One-time prompt to enable NOVIX `.nvx` file icons

## Installation

### Requirements

- Windows 10/11 x64
- Visual Studio Code 1.80 or newer
- NOVIX 2.0.2 All-in-One installer

**End users do not need to install Python.** The installer includes the standalone NOVIX runtime, and the VS Code extension bundles its own debugger executable. Python is used only when building NOVIX from source.

### Run a NOVIX program

Open PowerShell in the `interpreter` directory:

```powershell
novix main.nvx
```

Every NOVIX source file should begin with:

```novix
import novix.stdf
```

## Visual Studio Code Extension

The installable extension (version 1.10.0) is located at:

```text
vscode-extension/source/novix-language-support-1.10.0.vsix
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

- [Complete Language Reference (Markdown)](docs/NOVIX_Complete_Documentation.md) — read directly on GitHub.
- [Complete Documentation Notebook](docs/NOVIX_Complete_Documentation.ipynb) — open in Jupyter Notebook or VS Code.

The guide covers NOVIX syntax, data types, operators, arrays and all array methods, strings and string methods, control flow, functions, modules, OOP, advanced OOP, exceptions, CLI usage, and VS Code debugging.
## Project Version

Current Windows All-in-One installer version: **2.0.2**
VS Code extension version: **1.10.0**
The NOVIX interpreter implementation is Python-based internally, but the Windows end-user installer bundles the runtime and debugger so a separate Python installation is not required.
## License

See the LICENSE file for licensing terms.
