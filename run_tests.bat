@echo off
setlocal
cd /d "%~dp0interpreter"
echo [1/4] Compile interpreter and debugger runtime
python -m py_compile novix.py novix_debug_runtime.py || exit /b 1

echo [2/4] Interpreter regression suite
python test_novix.py || exit /b 1

echo [3/4] Module class and length syntax test
python novix.py ..\tests\regression\length_module\main.nvx || exit /b 1

echo [4/4] Debug adapter integration test
cd /d "%~dp0vscode-extension\source"
python -m py_compile novix_dap.py novix_debug_runtime.py || exit /b 1
python dap_integration_test.py || exit /b 1
node --check extension.js || exit /b 1

echo.
echo ALL AUTOMATED TESTS PASSED
endlocal
