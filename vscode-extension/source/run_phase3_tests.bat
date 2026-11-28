@echo off
setlocal
node --check extension.js || exit /b 1
node --check novix_semantic.js || exit /b 1
node phase3_semantic_test.js || exit /b 1
python -m py_compile novix_dap.py novix_debug_runtime.py || exit /b 1
python dap_stack_test.py || exit /b 1
python dap_integration_test.py || exit /b 1
echo NOVIX Phase 3 foundation tests passed.
