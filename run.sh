#!/usr/bin/env bash
# One-command launcher: starts the bot server + cloudflared tunnel, places one call,
# then tears everything down.
#
# Usage: ./run.sh <scenario_yaml> <output_dir>
# Example: ./run.sh scenarios/01_simple_scheduling.yaml recordings/call_01_simple_scheduling

set -euo pipefail

SCENARIO="${1:?Usage: ./run.sh <scenario_yaml>}"
# Each call auto-saves to a unique timestamped folder under recordings/.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
source .venv/bin/activate

cleanup() {
  echo "Shutting down..."
  [[ -n "${SERVER_PID:-}" ]] && kill "$SERVER_PID" 2>/dev/null || true
  [[ -n "${TUNNEL_PID:-}" ]] && kill "$TUNNEL_PID" 2>/dev/null || true
}
trap cleanup EXIT

echo "Starting bot server..."
python -m bot.server "$SCENARIO" > /tmp/pgai_server.log 2>&1 &
SERVER_PID=$!

echo "Starting cloudflared tunnel..."
./.bin/cloudflared tunnel --url http://localhost:8765 > /tmp/pgai_tunnel.log 2>&1 &
TUNNEL_PID=$!

echo "Waiting for tunnel URL..."
TUNNEL_URL=""
for _ in $(seq 1 30); do
  TUNNEL_URL="$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' /tmp/pgai_tunnel.log | head -1 || true)"
  [[ -n "$TUNNEL_URL" ]] && break
  sleep 1
done
[[ -z "$TUNNEL_URL" ]] && { echo "Tunnel failed to start. See /tmp/pgai_tunnel.log"; exit 1; }
echo "Tunnel: $TUNNEL_URL"

# Give the tunnel a moment to become reachable, then place the call.
sleep 3
echo "Placing call..."
python -m dialer.place_call "$TUNNEL_URL"

echo "Call placed. Press Ctrl+C to stop the server/tunnel once the call has ended."
wait "$SERVER_PID"
