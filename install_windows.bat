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

set "PATH=%PATH%;%LocalAppData%\Programs\Python\Python312;%LocalAppData%\Programs\Python\Python312\Scripts;%ProgramFiles%\nodejs;%LocalAppData%\Microsoft\WinGet\Links"

:: 2. Create target runtime directory
set "NOVA_HOME=%USERPROFILE%\.novashell"
if not exist "%NOVA_HOME%" mkdir "%NOVA_HOME%"

:: 3. Copy core, plugins, and video_studio into ~/.novashell
echo [2/6] Copying core, plugins, and video_studio to %NOVA_HOME%...
if exist "core" xcopy /E /I /Y "core" "%NOVA_HOME%\core" >nul
if exist "plugins" xcopy /E /I /Y "plugins" "%NOVA_HOME%\plugins" >nul
if exist "video_studio" xcopy /E /I /Y "video_studio" "%NOVA_HOME%\video_studio" >nul

:: 4. Create main NovaShell venv
echo [3/6] Setting up NovaShell Python virtual environment...
python -m venv "%NOVA_HOME%\venv"
call "%NOVA_HOME%\venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install google-genai rich python-dotenv pydantic google-api-python-client google-auth-oauthlib
if exist "pyproject.toml" pip install -e .
if exist "setup.py" pip install -e .
deactivate

:: 5. Create isolated Python venv for Video Studio (prefers Python 3.12 for Whisper/OpenCV/CUDA)
echo [4/6] Setting up isolated Video Studio Python environment...
where py >nul 2>nul && (
    py -3.12 -m venv "%NOVA_HOME%\video_studio\.venv" 2>nul || python -m venv "%NOVA_HOME%\video_studio\.venv"
) || (
    python -m venv "%NOVA_HOME%\video_studio\.venv"
)
call "%NOVA_HOME%\video_studio\.venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if exist "requirements-studio.txt" (
    pip install -r requirements-studio.txt
) else (
    pip install faster-whisper ctranslate2 numpy pydantic opencv-python-headless google-genai psutil
)
:: Optional CUDA runtime wheels for NVIDIA RTX GPUs (safe if skipped)
where nvidia-smi >nul 2>nul && (
    pip install nvidia-cublas-cu12 nvidia-cudnn-cu12 || echo [WARN] CUDA runtime wheels skipped; CPU fallback remains active.
)
deactivate

:: 6. Install Node.js dependencies for Remotion video_studio
if exist "%NOVA_HOME%\video_studio\package.json" (
    echo [5/6] Installing Remotion dependencies in video_studio...
    pushd "%NOVA_HOME%\video_studio"
    call npm install
    popd
)

:: 7. Register global nova.cmd wrapper
echo [6/6] Registering global 'nova' command...
set "BIN_DIR=%USERPROFILE%\AppData\Local\Microsoft\WindowsApps"
(
    echo @echo off
    echo set "PYTHONPATH=%CD%;%NOVA_HOME%;%%PYTHONPATH%%"
    echo "%NOVA_HOME%\venv\Scripts\python.exe" -m novashell.cli %%*
) > "%BIN_DIR%\nova.cmd"

echo ===================================================
echo Installation Complete!
echo Copy your .env (GEMINI_API_KEY) into: %NOVA_HOME%
echo Test hardware detection with:
echo   "%NOVA_HOME%\video_studio\.venv\Scripts\python.exe" "%NOVA_HOME%\core\video_studio_engine.py" --probe-only
echo ===================================================
pause
