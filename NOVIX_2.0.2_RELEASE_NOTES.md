# NOVIX 2.0.2 — Python-independent Windows release (candidate)

## What's new

- Run Current File launches the installed standalone `novix.exe`; it does not call system Python.
- Debugging uses a self-contained `novix-debug.exe` bundled inside the VS Code extension.
- The debug adapter loads its NOVIX debug runtime from the PyInstaller bundle (`sys._MEIPASS`), not from an external Python installation.
- The extension offers a one-time **Enable NOVIX Icons** prompt on first `.nvx` language activation. Choosing it sets the contributed `novix-icons` theme globally; choosing to keep the current theme preserves the user's existing icon-theme preference.
- Removed end-user Python interpreter settings from the extension manifest.
- All-in-One installer version: 2.0.2.
- VS Code extension version: 1.10.0.

## Important distinction

The NOVIX interpreter is still implemented in Python internally. Python is required on the developer/build machine to build `novix.exe` and `novix-debug.exe`; it is not required on end-user Windows machines after installation.

## Build

Run `BUILD_NOVIX_2.0.2_FINAL.ps1` from the repository root on Windows. The build validates the existing standalone runtime, builds the debugger executable with PyInstaller, runs a Debug Adapter Protocol smoke test that executes a NOVIX sample, packages and inspects the VSIX, then compiles the Inno Setup installer.

Do not publish the release until the build script completes and the generated installer is tested on a clean Windows account or VM without Python installed.
