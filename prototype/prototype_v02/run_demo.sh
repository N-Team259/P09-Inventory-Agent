#!/usr/bin/env bash
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
UI="$ROOT/interface"
LOG_UI="/tmp/nteam-ui.log"
LOG_API="/tmp/nteam-api.log"

# stop previous demo listeners (only these two ports)
for PORT in 8011 8000; do
  PID=$(ss -ltnp 2>/dev/null | grep ":$PORT " | sed -n 's/.*pid=\([0-9]*\).*/\1/p' | head -n1)
  if [ -n "$PID" ]; then kill "$PID" 2>/dev/null || true; fi
done
sleep 0.3

# start backend (P09 prototype API)
cd "$ROOT"
nohup python3 main.py > "$LOG_API" 2>&1 < /dev/null &
echo "API_PID=$!"

# start UI (serves interface + proxies /api to backend)
cd "$UI"
nohup python3 serve.py > "$LOG_UI" 2>&1 < /dev/null &
echo "UI_PID=$!"

sleep 1
echo "---"
echo "Demo URL: http://127.0.0.1:8011/"
echo "API:      http://127.0.0.1:8000/api/health"
echo "UI log:   $LOG_UI"
echo "API log:  $LOG_API"
