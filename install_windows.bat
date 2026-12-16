@echo off
setlocal enabledelayedexpansion

echo ===================================================
echo   NovaShell Windows Enterprise Installer
echo ===================================================

:: 1. Install core dependencies via winget if missing
where python >nul 2>nul || (
    echo [1/6] Installing Python 3.12...
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
)
where node >nul 2>nul || (
    echo [1/6] Installing Node.js LTS...
    winget install -e --id OpenJS.NodeJS.LTS --accept-package-agreements --accept-source-agreements
)
where ffmpeg >nul 2>nul || (
    echo [1/6] Installing FFmpeg...
    winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements
)

:: Refresh PATH for current session
set "PATH=%PATH%;%LocalAppData%\Programs\Python\Python312;%LocalAppData%\Programs\Python\Python312\Scripts;%ProgramFiles%\nodejs;%LocalAppData%\Microsoft\WinGet\Links"

:: 2. Create target runtime directory
set "NOVA_HOME=%USERPROFILE%\.novashell"
if not exist "%NOVA_HOME%" mkdir "%NOVA_HOME%"

:: 3. Copy plugins and video_studio into ~/.novashell
echo [2/6] Copying plugins and video_studio to %NOVA_HOME%...
if exist "plugins" xcopy /E /I /Y "plugins" "%NOVA_HOME%\plugins" >nul
if exist "video_studio" xcopy /E /I /Y "video_studio" "%NOVA_HOME%\video_studio" >nul

:: 4. Create Python virtual environment and install packages
echo [3/6] Setting up Python virtual environment...
python -m venv "%NOVA_HOME%\venv"
call "%NOVA_HOME%\venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if exist "requirements.txt" pip install -r requirements.txt
pip install -e .
pip install google-api-python-client google-auth-oauthlib faster-whisper

:: 5. Install Node.js dependencies for Remotion video_studio
if exist "%NOVA_HOME%\video_studio\package.json" (
    echo [4/6] Installing Remotion dependencies in video_studio...
    pushd "%NOVA_HOME%\video_studio"
    call npm install
    popd
)

:: 6. Create global nova.cmd wrapper so 'nova' works from any terminal
echo [5/6] Registering global 'nova' command...
set "BIN_DIR=%USERPROFILE%\AppData\Local\Microsoft\WindowsApps"
(
    echo @echo off
    echo "%NOVA_HOME%\venv\Scripts\python.exe" -m novashell.cli %%*
) > "%BIN_DIR%\nova.cmd"

echo ===================================================
echo [6/6] Installation Complete!
echo IMPORTANT: Copy your .env, credentials.json, and token.json
echo            manually into: %NOVA_HOME%
echo Then open a NEW PowerShell window and run: nova
echo ===================================================
pause
