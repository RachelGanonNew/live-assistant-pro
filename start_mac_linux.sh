#!/bin/bash
echo "================================================"
echo " LiveAssist Pro - Mac/Linux Startup"
echo "================================================"

# Load .env if it exists
if [ -f ".env" ]; then
    export $(cat .env | grep -v '#' | xargs)
fi

# Prompt if key not set
if [ -z "$GEMINI_API_KEY" ]; then
    read -p "Enter your Gemini API key: " GEMINI_API_KEY
    export GEMINI_API_KEY
fi

echo "Installing dependencies..."
cd backend
pip install -r requirements.txt --upgrade

echo "Starting backend on http://localhost:8000 ..."
uvicorn main:app --host 0.0.0.0 --port 8000
