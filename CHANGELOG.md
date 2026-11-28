## v1.9.6 - Bundled Runtime Reliability

- Prefer the interpreter shipped inside the extension when a workspace has no local novix.py.
- Preserve explicit absolute interpreter paths as user overrides.
- Verify the packaged VSIX contains the NOVIX runtime and debugger support files before release.
- Keep array and string method autocomplete from v1.9.5.
## v1.9.5 - NOVIX Method Autocomplete

- Added context-aware array method completions.
- Added string method completions.
- Improved receiver type detection for typed array declarations.
- Preserved existing NOVIX language features.
# NOVIX Changelog

## v1.9.1 - Terminal and Toolbar Correction

- Runner terminal lookup searches the existing VS Code terminal list by the exact name `NOVIX Runner` before creating a terminal.
- Runner reference is module-scoped and reattached during extension activation.
- Terminal close events clear the cached reference.
- Run and Debug commands use distinct custom SVG icons (green Play and amber Debug).
- Run and Debug remain separate commands; Debug starts a NOVIX DAP session.

### Validation

- Source-level checks and package integrity checks are performed for this build.
- Actual VS Code graphical UI and terminal behaviour require confirmation in the user's VS Code installation.

