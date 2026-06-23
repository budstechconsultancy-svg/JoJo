@echo off
title Jojo Assistant Pi Deployer
echo ============================================================
echo         JOJO AI ASSISTANT PI DEPLOYMENT SCRIPT
echo ============================================================
echo Target Raspberry Pi: budstech@192.168.1.22
echo Target Directory:   /home/budstech/jojo/
echo ============================================================
echo.

:: Verify network connection to Pi first
echo [1/3] Pinging Raspberry Pi at 192.168.1.22...
ping -n 2 192.168.1.22 >nul
if %errorlevel% neq 0 (
    echo [!] ERROR: Could not ping Raspberry Pi 5.
    echo Please make sure your computer and Raspberry Pi are on the same network.
    echo Current target IP: 192.168.1.22
    pause
    exit /b %errorlevel%
)
echo [*] Ping successful!
echo.

:: Sync folder via SCP
echo [2/3] Copying project files to Raspberry Pi...
echo (You may be prompted for the password for user 'budstech')
echo.

:: Create target folder on Pi first
ssh budstech@192.168.1.22 "mkdir -p /home/budstech/jojo"

:: Copy files recursively. Exclude cache directory if it exists on Windows.
scp -r config.py assistant.py audio_handler.py camera_handler.py gui.py main.py requirements.txt database.json budstech@192.168.1.22:/home/budstech/jojo/

if %errorlevel% neq 0 (
    echo [!] ERROR: Transfer failed. Verify SSH is enabled on your Raspberry Pi.
    echo Run 'sudo raspi-config' -> Interface Options -> SSH -> Enable.
    pause
    exit /b %errorlevel%
)
echo.
echo [*] Transfer complete!
echo.

echo [3/3] To run the assistant on your Raspberry Pi:
echo ------------------------------------------------------------
echo SSH into your Pi:
echo   ssh budstech@192.168.1.22
echo.
echo Go to the folder:
echo   cd /home/budstech/jojo/
echo.
echo Create environment keys file:
echo   nano .env
echo   (Add: GEMINI_API_KEY=your_key)
echo   (Add: ELEVENLABS_API_KEY=your_key)
echo.
echo Install requirements:
echo   pip install -r requirements.txt
echo.
echo Run Jojo:
echo   python main.py
echo ------------------------------------------------------------
echo.
pause
