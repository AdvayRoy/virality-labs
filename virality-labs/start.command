#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PORT="${PORT:-8766}"
(
    for _ in {1..180}; do
        if curl -fsS --max-time 1 "http://127.0.0.1:$PORT/api/status" 2>/dev/null | grep -q '"devin_mode"'; then
            open "http://127.0.0.1:$PORT"
            exit
        fi
        sleep 1
    done
) &
exec ./run.sh
