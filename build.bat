@echo off
REM  Open-IV - gera o executavel unico (Windows 10/11)
REM  Uso: duplo clique, ou ".\build.bat" num terminal (alguns terminais exigem o ".\").
cd /d "%~dp0"
for /f "delims=" %%V in ('python -c "from open_iv import VERSAO; print(VERSAO)"') do set "VERSAO=%%V"
echo Open-IV %VERSAO%
echo [1/3] Instalando dependencias...
python -m pip install -r requirements.txt pyinstaller
if %ERRORLEVEL% NEQ 0 (
    echo  [ERRO] Falha ao instalar as dependencias.
    pause
    exit /b 1
)
echo [2/3] Testando o motor com o simulador (3-4 min)...
python testes\teste_motor.py && python testes\teste_1_2.py && python testes\teste_1_3.py
if %ERRORLEVEL% NEQ 0 (
    echo  [ERRO] Os testes falharam. O executavel NAO foi gerado.
    pause
    exit /b 1
)
echo [3/3] Empacotando com PyInstaller...
python -m PyInstaller --noconfirm --onefile --windowed --name Open-IV ^
  --collect-data customtkinter --hidden-import=serial.tools.list_ports Open-IV.py
if %ERRORLEVEL% NEQ 0 (
    echo  [ERRO] O PyInstaller falhou. Veja as mensagens acima.
    pause
    exit /b 1
)
echo.
echo Executavel do Open-IV %VERSAO% em: dist\Open-IV.exe
pause
