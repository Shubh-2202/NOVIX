# NOVIX Language Support

Language support for **NOVIX** (`.nvx`) files in Visual Studio Code. The extension connects the NOVIX interpreter and developer tools with the editor.

## Features

- **Syntax highlighting** for NOVIX source files (`.nvx`).
- **Code snippets** for common NOVIX constructs.
- **Run current file** using a reusable `NOVIX Runner` terminal.
- **Source-level debugging** with breakpoints, Continue, Step Over, local-variable inspection, and Call Stack inspection.
- **Language tooling** including diagnostics, completion, cross-file definition support, semantic tokens, and inlay hints.
- **Document formatting** and the NOVIX file icon theme.

## Requirements

- Visual Studio Code 1.80 or newer.
- Python 3 installed and available on your `PATH` (or configured with `novix.interpreterPath`).
- The NOVIX interpreter and standard-library files. Get them from the [NOVIX GitHub repository](https://github.com/Shubh-2202/NOVIX).

## Setup

1. Install this extension from the Visual Studio Marketplace.
2. Clone or download the [NOVIX repository](https://github.com/Shubh-2202/NOVIX).
3. Open the NOVIX project folder in VS Code.
4. If needed, open **Preferences: Open Workspace Settings (JSON)** and set the interpreter paths. For the repository layout, use:

```json
{
  "novix.interpreterPath": "python",
  "novix.interpreterFile": "interpreter/novix.py"
}
```

5. Open a `.nvx` file. NOVIX programs should import the standard library at the start:

```novix
import novix.stdf
```

## Commands and shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl+F5` | Run the current NOVIX file |
| `Ctrl+Alt+F5` | Start the NOVIX debugger |
| `F5` | Continue execution while debugging |
| `F10` | Step Over while debugging |
| `Shift+Alt+F` | Format the current document |

To set a breakpoint, click the gutter to the left of a line number in a `.nvx` file. Start debugging with `Ctrl+Alt+F5`. The Variables and Call Stack views are available in the Run and Debug sidebar.

## Example

```novix
import novix.stdf

a = 10
b = 20
out(a + b)
```

Run the current file to see `30` in the NOVIX Runner terminal.

## Support and source code

- [Source code](https://github.com/Shubh-2202/NOVIX)
- [Report an issue](https://github.com/Shubh-2202/NOVIX/issues)

## License

This extension is distributed under the [MIT License](https://github.com/Shubh-2202/NOVIX/blob/main/LICENSE).
