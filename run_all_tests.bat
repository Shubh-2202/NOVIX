
@echo off
setlocal

cd /d "%~dp0"

echo.
echo ========================================
echo       NOVIX PHASE 3 FULL QA TEST
echo ========================================
echo.

echo [1/10] Running interpreter tests...
python -m unittest -v interpreter\test_novix.py
if errorlevel 1 goto :fail

pushd "%~dp0vscode-extension\source"
if errorlevel 1 (
    echo ERROR: VS Code extension source folder not found.
    goto :fail
)

echo.
echo [2/10] Checking extension.js...
node --check extension.js
if errorlevel 1 goto :fail

echo.
echo [3/10] Checking NOVIX parser...
node --check novix_parser.js
if errorlevel 1 goto :fail

echo.
echo [4/10] Checking semantic engine...
node --check novix_semantic.js
if errorlevel 1 goto :fail

echo.
echo [5/10] Checking language server...
node --check novix-language-server.js
if errorlevel 1 goto :fail

echo.
echo [6/10] Running semantic tests...
node phase3_semantic_test.js
if errorlevel 1 goto :fail

echo.
echo [7/10] Running parser tests...
node phase3_parser_test.js
if errorlevel 1 goto :fail

echo.
echo [8/10] Running LSP integration tests...
python lsp_integration_test.py
if errorlevel 1 goto :fail

echo.
echo [9/10] Running diagnostics tests...
node phase2_diagnostics_test.js
if errorlevel 1 goto :fail

echo.
echo [10/10] Running debugger tests...
python dap_stack_test.py
if errorlevel 1 goto :fail

python dap_integration_test.py
if errorlevel 1 goto :fail

popd

echo.
echo ========================================
echo       ALL NOVIX QA TESTS PASSED!
echo ========================================
echo.
exit /b 0

:fail
echo.
echo ========================================
echo       NOVIX QA TEST FAILED!
echo       Check the error above.
echo ========================================
echo.
exit /b 1
