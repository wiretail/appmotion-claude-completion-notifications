@echo off

REM If running from a different directory, such as at startup, uncomment the following line and change the path to your apps directory
REM cd c:\path\to\app

start "" pythonw "%~dp0main.py"
