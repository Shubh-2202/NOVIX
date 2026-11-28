NOVIX Debugger 1.5.6

Requirements: Python available as the configured novix.interpreterPath (default: python).

Usage:
1. Open a .nvx file.
2. Click the Run and Debug view, choose NOVIX: Debug current file, or press F5.
3. Click the gutter beside a line number to set a breakpoint.
4. Use Continue (F5), Step Over (F10), Step Into (F11), Step Out (Shift+F11), or Pause.
5. Inspect Locals in the VARIABLES panel and evaluate supported NOVIX expressions in the Debug Console.
6. Conditional breakpoints are supported: right-click a breakpoint, choose Edit Breakpoint, and enter a NOVIX expression such as `count == 5`.

Breakpoints are validated against the opened source file. Conditional expressions are evaluated when execution reaches that line; if the expression errors, the debugger reports the error and pauses there.

The debugger uses the bundled NOVIX runtime snapshot included with this extension. Keep it aligned with your project interpreter when the language runtime changes.

Runtime alignment note (v1.6.2): the bundled debug runtime is a debug-instrumented snapshot of the NOVIX interpreter. The build QA compares the top-level function/class definition inventory against the supplied interpreter source. When interpreter semantics change, regenerate the debug snapshot and rerun runtime + DAP integration tests before release.
