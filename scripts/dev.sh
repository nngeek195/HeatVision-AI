#!/usr/bin/env bash
# Start the HeatVision AI backend (FastAPI) and frontend (Next.js).
# First run installs dependencies automatically. Stop both with Ctrl+C.
# Ports default to 8010 / 3010 (8000 / 3000 are commonly used by other projects);
# override with:  BACKEND_PORT=8020 FRONTEND_PORT=3020 ./scripts/dev.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
BACKEND_PORT="${BACKEND_PORT:-8010}"
FRONTEND_PORT="${FRONTEND_PORT:-3010}"

port_in_use() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
for port in "$BACKEND_PORT" "$FRONTEND_PORT"; do
  if port_in_use "$port"; then
    echo "Port $port is already in use. Choose others, e.g.:" >&2
    echo "  BACKEND_PORT=8020 FRONTEND_PORT=3020 ./scripts/dev.sh" >&2
    exit 1
  fi
done

# Tell each side where the other one lives.
export CORS_ORIGINS="[\"http://localhost:$FRONTEND_PORT\"]"
export NEXT_PUBLIC_API_BASE_URL="http://localhost:$BACKEND_PORT"

if [[ ! -f "$ROOT/.env" ]]; then
  echo "Missing .env — copy .env.example to .env and fill in the values." >&2
  exit 1
fi

# --- Backend setup
if [[ ! -x "$BACKEND/.venv/bin/python" ]]; then
  echo "Creating Python virtual environment..."
  python3 -m venv "$BACKEND/.venv"
fi
if ! "$BACKEND/.venv/bin/python" -c "import fastapi, uvicorn, pydantic_settings" 2>/dev/null; then
  echo "Installing backend dependencies..."
  "$BACKEND/.venv/bin/pip" install -q -r "$BACKEND/requirements-dev.txt"
fi

# --- Frontend setup
if [[ ! -d "$FRONTEND/node_modules" ]]; then
  echo "Installing frontend dependencies..."
  (cd "$FRONTEND" && npm install --no-audit --no-fund)
fi

# --- Run both; stop both on exit
# Each service gets its own process group (setsid) so cleanup also stops
# grandchildren such as `next-server`, which otherwise outlive `npm run dev`.
pids=()
cleanup() {
  trap - EXIT INT TERM
  for pid in "${pids[@]}"; do kill -TERM -- "-$pid" 2>/dev/null || true; done
  sleep 1
  for pid in "${pids[@]}"; do kill -KILL -- "-$pid" 2>/dev/null || true; done
}
trap cleanup EXIT INT TERM

setsid bash -c "cd '$BACKEND' && exec .venv/bin/uvicorn app.main:app --reload --port '$BACKEND_PORT'" &
pids+=($!)
setsid bash -c "cd '$FRONTEND' && exec npm run dev -- --port '$FRONTEND_PORT'" &
pids+=($!)

echo
echo "  Backend : http://localhost:$BACKEND_PORT  (API docs: /docs, health: /health/ready)"
echo "  Frontend: http://localhost:$FRONTEND_PORT"
echo "  Press Ctrl+C to stop."
echo

wait -n "${pids[@]}"
