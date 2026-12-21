@echo off
cd /d "%~dp0"
:otra_vez
echo ==== %DATE% %TIME% -- arrancando ==== >> registro.log
"C:\Program Files\nodejs\node.exe" k2-puente.js >> registro.log 2>&1
if %ERRORLEVEL%==2 (
  echo Falta config.json o no trae la cuenta del taller: copia config.example.json a config.json y completalo. Mas detalle en registro.log.
  pause
  exit /b 2
)
echo ==== %DATE% %TIME% -- termino con codigo %ERRORLEVEL%, reintentando en 5s ==== >> registro.log
timeout /t 5 /nobreak >nul
goto otra_vez
