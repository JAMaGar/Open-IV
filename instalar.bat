@echo off
chcp 65001 >nul
setlocal
title Open-IV - Instalador
cd /d "%~dp0"
echo.
python --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo  [ERRO] Python nao encontrado. Instale Python 3.10+ e marque "Add Python to PATH".
    pause
    exit /b 1
)
for /f "delims=" %%V in ('python -c "import sys; sys.path.insert(0, '.'); from open_iv import VERSAO; print(VERSAO)"') do set "NOVA=%%V"
set "INSTALL_DIR=%LOCALAPPDATA%\Open-IV"
set "ATUAL="
if exist "%INSTALL_DIR%\open_iv\__init__.py" (
    for /f "delims=" %%V in ('python -c "import sys; sys.path.insert(0, r'%INSTALL_DIR%'); from open_iv import VERSAO; print(VERSAO)"') do set "ATUAL=%%V"
)
if defined ATUAL (
    echo  Open-IV - atualizacao da versao %ATUAL% para %NOVA%
) else (
    echo  Open-IV %NOVA% - instalacao nova
)
echo  ================================================================
echo  Pasta: %INSTALL_DIR%
echo  Os dados medidos e a configuracao (%APPDATA%\Open-IV) nao sao alterados.
echo.

REM --- o programa instalado nao pode estar aberto (continuaria rodando a versao antiga)
powershell -NoProfile -Command "if (Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*Open-IV\Open-IV.py*' }) { exit 1 } else { exit 0 }" >nul 2>&1
if %ERRORLEVEL% EQU 1 (
    echo  [AVISO] O Open-IV instalado esta aberto. Feche o programa antes de continuar.
    echo          Se houver uma medida em andamento, NAO continue: feche esta janela.
    pause
)

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"

echo  [1/5] Copiando arquivos...
set "REQ_IGUAL="
if exist "%INSTALL_DIR%\requirements.txt" (
    fc /b "%~dp0requirements.txt" "%INSTALL_DIR%\requirements.txt" >nul 2>&1 && set "REQ_IGUAL=1"
)
REM arquivos removidos numa versao nova nao podem sobrar da antiga
if exist "%INSTALL_DIR%\open_iv" rmdir /s /q "%INSTALL_DIR%\open_iv"
if exist "%INSTALL_DIR%\testes" rmdir /s /q "%INSTALL_DIR%\testes"
copy /Y "%~dp0Open-IV.py" "%INSTALL_DIR%\" >nul
copy /Y "%~dp0requirements.txt" "%INSTALL_DIR%\" >nul
copy /Y "%~dp0README.md" "%INSTALL_DIR%\" >nul
xcopy /E /I /Y /Q "%~dp0open_iv" "%INSTALL_DIR%\open_iv" >nul
xcopy /E /I /Y /Q "%~dp0testes" "%INSTALL_DIR%\testes" >nul
for /d /r "%INSTALL_DIR%\open_iv" %%D in (__pycache__) do if exist "%%D" rmdir /s /q "%%D"

echo  [2/5] Ambiente virtual...
if not exist "%INSTALL_DIR%\venv\Scripts\python.exe" (
    set "REQ_IGUAL="
    python -m venv "%INSTALL_DIR%\venv"
    if errorlevel 1 (
        echo  [ERRO] Falha ao criar o ambiente virtual.
        pause
        exit /b 1
    )
)

echo  [3/5] Dependencias...
if defined REQ_IGUAL (
    echo        Sem mudancas desde a ultima instalacao; pulando.
) else (
    "%INSTALL_DIR%\venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
    "%INSTALL_DIR%\venv\Scripts\python.exe" -m pip install -r "%INSTALL_DIR%\requirements.txt"
    if errorlevel 1 (
        echo  [ERRO] Falha ao instalar as dependencias.
        pause
        exit /b 1
    )
)

echo  [4/5] Autoteste com o simulador (3-4 min; recomendado na instalacao nova)
set "TESTAR=S"
if defined ATUAL set /p "TESTAR=       Rodar o autoteste agora? (S/N) [S]: "
if /i "%TESTAR%"=="S" (
    "%INSTALL_DIR%\venv\Scripts\python.exe" "%INSTALL_DIR%\testes\teste_motor.py" >"%INSTALL_DIR%\teste_instalacao.txt" 2>&1
    if errorlevel 1 (
        echo  [AVISO] O autoteste falhou; veja %INSTALL_DIR%\teste_instalacao.txt
    ) else (
        echo        Autoteste OK.
    )
) else (
    echo        Autoteste pulado.
)

echo  [5/5] Atalhos...
set "VBS=%INSTALL_DIR%\Open-IV.vbs"
> "%VBS%" echo Set WshShell = CreateObject("WScript.Shell")
>> "%VBS%" echo WshShell.Run """%INSTALL_DIR%\venv\Scripts\pythonw.exe"" ""%INSTALL_DIR%\Open-IV.py""", 0, False
set "VBS2=%INSTALL_DIR%\Open-IV (simulador).vbs"
> "%VBS2%" echo Set WshShell = CreateObject("WScript.Shell")
>> "%VBS2%" echo WshShell.Run """%INSTALL_DIR%\venv\Scripts\pythonw.exe"" ""%INSTALL_DIR%\Open-IV.py"" --simular mis", 0, False

set "DESKTOP="
for /f "skip=2 tokens=1,2*" %%A in ('reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders" /v Desktop 2^>nul') do call set "DESKTOP=%%C"
if not defined DESKTOP if exist "%USERPROFILE%\Desktop" set "DESKTOP=%USERPROFILE%\Desktop"
if not defined DESKTOP if exist "%USERPROFILE%\OneDrive\Desktop" set "DESKTOP=%USERPROFILE%\OneDrive\Desktop"
if defined DESKTOP (
    copy /Y "%VBS%" "%DESKTOP%\Open-IV.vbs" >nul 2>nul
    echo        Atalho em %DESKTOP%
) else (
    echo        Crie um atalho para: %VBS%
)
echo.
if defined ATUAL (
    echo  ATUALIZACAO CONCLUIDA: %ATUAL% -^> %NOVA%
) else (
    echo  INSTALACAO CONCLUIDA: Open-IV %NOVA%
)
echo  Para treinar sem o instrumento: "%VBS2%"
echo.
pause
