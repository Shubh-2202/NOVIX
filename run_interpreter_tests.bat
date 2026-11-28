@echo off
cd /d "%~dp0interpreter"
python -m py_compile novix.py test_novix.py
if errorlevel 1 exit /b 1
python -m unittest -v test_novix.py
if errorlevel 1 exit /b 1
python novix.py main.nvx
if errorlevel 1 exit /b 1
python novix.py ..\tests\stress\novix-phase2-heavy-test.nvx
if errorlevel 1 exit /b 1
echo.
echo NOVIX INTERPRETER TESTS COMPLETED
pause
