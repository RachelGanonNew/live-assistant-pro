@echo off
echo ================================================
echo  LiveAssist Pro - Windows Startup
echo ================================================

:: Check for API key
if "%GEMINI_API_KEY%"=="" (
    set /p GEMINI_API_KEY="Enter your Gemini API key: "
)

echo Starting backend...
cd backend
pip install -r requirements.txt --upgrade
uvicorn main:app --host 0.0.0.0 --port 8000
