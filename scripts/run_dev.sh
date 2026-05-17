#!/usr/bin/env bash
# Convenience script — launches API + Streamlit UI together
set -e
cd "$(dirname "$0")/.."

# Run uvicorn in background
echo "Starting FastAPI on :8000..."
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
API_PID=$!

# Trap to kill API when script exits
trap "kill $API_PID 2>/dev/null || true" EXIT

# Brief wait so API binds first
sleep 2

echo "Starting Streamlit on :8501..."
streamlit run ui/app.py --server.port 8501 --server.headless true
