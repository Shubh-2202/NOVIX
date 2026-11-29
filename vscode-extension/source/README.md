# NOVIX Language Support

Language support for **NOVIX** (`.nvx`) files in Visual Studio Code. The extension connects the NOVIX interpreter and developer tools with the editor.

## Features

- **Syntax highlighting** for NOVIX source files (`.nvx`).
- **Code snippets** for common NOVIX constructs.
- **Run current file** using a reusable `NOVIX Runner` terminal.
- **Source-level debugging** with breakpoints, Continue, Step Over, local-variable inspection, and Call Stack inspection.
- **Language tooling** including diagnostics, completion, cross-file definition support, semantic tokens, and inlay hints.
- **Document formatting** and a one-time prompt to enable the NOVIX file icon theme.
- **Python-independent Run and Debug** using the installed `novix.exe` runtime and bundled `novix-debug.exe` adapter.

## Requirements

- Windows 10/11 x64.
- Visual Studio Code 1.80 or newer.
- The NOVIX 2.0.2 All-in-One installer (includes `novix.exe` and this extension).

A separate system Python installation is **not required** for running or debugging NOVIX programs. Python is used only by contributors who build the interpreter/debugger from source.

## Setup

1. Run the NOVIX 2.0.2 All-in-One installer; it installs the runtime and this extension when VS Code is detected.
2. Restart VS Code so the NOVIX runtime is available on `PATH`.
3. Open a `.nvx` file. On first use, choose **Enable NOVIX Icons** when prompted if you want the NOVIX file icon theme. NOVIX programs should import the standard library at the start:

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
