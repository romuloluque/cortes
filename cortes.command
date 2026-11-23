#!/bin/zsh
# Abre o sistema de cortes: http://localhost:8765
cd "$(dirname "$0")"
if ! curl -s -o /dev/null http://localhost:8765/api/styles; then
  .venv/bin/python -m uvicorn app.server:app --host 127.0.0.1 --port 8765 --log-level warning &
  for i in {1..40}; do curl -s -o /dev/null http://localhost:8765/api/styles && break; sleep 0.25; done
fi
open http://localhost:8765
wait
