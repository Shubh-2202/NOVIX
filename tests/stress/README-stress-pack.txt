NOVIX PHASE 2 FINAL STRESS PACK
================================

FILES
- main.nvx: executable runtime stress test.
- qa_math.nvx, qa_text.nvx: imported helper modules.
- ide_workspace/: core_symbols.nvx plus 12 usage files for workspace indexing.
- diagnostics_fixtures/diagnostics_expected.nvx: intentionally invalid file for editor diagnostics ONLY.

RUNTIME TEST
1. Keep main.nvx, qa_math.nvx and qa_text.nvx in the same folder.
2. Run from that folder:
   python novix.py main.nvx
3. Expected final line:
   === ALL RUNTIME ASSERTIONS PASSED ===
4. The test prints PASS sections for functions/modules, 250k loop iterations,
   20k-element arrays, strings, OOP/inheritance, control flow, exceptions,
   boolean expressions and interpolation.

VS CODE PHASE 2 IDE TEST
1. Open the ide_workspace folder in VS Code with NOVIX Language Support 1.6.1.
2. In usage_01.nvx, test F12 on calculateScore and sharedValue.
3. Test Shift+F12 and F2 on calculateScore. Review all edits before accepting rename.
4. Test Ctrl+T for PhaseTwoEngine and calculateScore.
5. Test completion after engine. and this. in the class context.
6. Test signature help at calculateScore( and after the comma.
7. Open diagnostics_fixtures/diagnostics_expected.nvx separately and inspect:
   - unsupported null literal
   - unused import warning
   - unknown variable warning
   - function argument count mismatch
   - unclosed '[' delimiter

DEBUGGER TEST
Use main.nvx and set breakpoints inside sumLoop, factorial, and AdvancedCounter.total.
Verify F5, conditional breakpoint, Pause, Continue, Step Over, Step Into,
Step Out, Variables, Call Stack, and Debug Console.

IMPORTANT
The Python interpreter runtime test can be executed here. VS Code UI actions
(F12, rename, completion, diagnostics and interactive DAP debugging) must be
verified in the user's VS Code installation; this pack does not claim those
UI checks were automated.
