@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv-backtest\Scripts\python.exe" (
  py -3.11 -m venv .venv-backtest
  if errorlevel 1 goto failed
)
".venv-backtest\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv-backtest\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502
if errorlevel 1 goto failed
exit /b 0
:failed
echo Backtesting startup failed. Review the error above. Python 3.11 is required for initial setup.
pause
exit /b 1
