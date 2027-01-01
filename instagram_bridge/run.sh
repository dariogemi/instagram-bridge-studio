#!/usr/bin/env bash
set -euo pipefail

mkdir -p /data /data/media

PORT="${PORT:-8785}"
LOG_LEVEL="${LOG_LEVEL:-info}"

if [ -f /data/options.json ]; then
  OPT_LEVEL=$(python3 -c "import json; d=json.load(open('/data/options.json')); print(str(d.get('log_level','info')).lower())" 2>/dev/null || echo "info")
  LOG_LEVEL="$OPT_LEVEL"
fi

exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "$PORT" \
  --log-level "$LOG_LEVEL" \
  --timeout-keep-alive 65 \
  --proxy-headers \
  --forwarded-allow-ips="*"
