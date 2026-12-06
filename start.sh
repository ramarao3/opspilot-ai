#!/bin/sh
set -eu
cd /app
python -m uvicorn voice_server:app --host 127.0.0.1 --port 8000 &
FASTAPI_PID=$!
python -m streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --server.enableCORS false --server.enableXsrfProtection true &
STREAMLIT_PID=$!
cleanup() {
  kill "$FASTAPI_PID" "$STREAMLIT_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM
exec nginx -g 'daemon off;'
