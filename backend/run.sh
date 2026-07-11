#!/bin/bash
echo "========================================"
echo "  TestAgent - Backend Startup"
echo "========================================"

cd "$(dirname "$0")"

# Check .env file
if [ ! -f ".env" ]; then
    echo "[.env not found] copying from .env.example ..."
    cp .env.example .env
    echo "[tip] please edit .env to configure your API Key"
fi

# Start service
echo "Starting backend (http://localhost:8000)..."
echo "========================================"
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
