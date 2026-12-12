#!/bin/sh
set -eu
cd /app
python -m uvicorn voice_server_v2:app --host 127.0.0.1 --port 8000 &
FASTAPI_PID=$!
python -m streamlit run dashboard_v2.py --server.address 127.0.0.1 --server.port 8501 --server.headless true &
STREAMLIT_PID=$!
trap 'kill "$FASTAPI_PID" "$STREAMLIT_PID" 2>/dev/null || true' EXIT INT TERM
exec nginx -g 'daemon off;'
