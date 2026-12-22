#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DUMP="${1:-$ROOT/docker/data/fusionpbx_pgsql_2026-12-21.sql}"
EXPECT_BYTES="${EXPECT_BYTES:-31763938273}"
DOWNLOAD_PID="${DOWNLOAD_PID:-}"
CONTAINER="fusionpbx-api-prod-pg"
PORT="55433"
STATUS="$ROOT/docker/data/prod-restore.status"

mkdir -p "$ROOT/docker/data"
echo "waiting $(date -Is)" > "$STATUS"

if [[ -n "$DOWNLOAD_PID" ]]; then
  while kill -0 "$DOWNLOAD_PID" 2>/dev/null; do
    sleep 15
  done
fi

for _ in $(seq 1 120); do
  if [[ -f "$DUMP" ]] && [[ "$(stat -c %s "$DUMP")" == "$EXPECT_BYTES" ]]; then
    break
  fi
  sleep 15
done

size="$(stat -c %s "$DUMP")"
if [[ "$size" != "$EXPECT_BYTES" ]]; then
  echo "dump incomplete size=$size expected=$EXPECT_BYTES" | tee "$STATUS"
  exit 1
fi

pg_restore -l "$DUMP" >/dev/null

if docker ps -a --format '{{.Names}}' | grep -qx "$CONTAINER"; then
  docker rm -f "$CONTAINER" >/dev/null
fi

docker run -d --name "$CONTAINER" \
  -e POSTGRES_USER=fusionpbx \
  -e POSTGRES_PASSWORD=fusionpbx \
  -e POSTGRES_DB=fusionpbx \
  -p "127.0.0.1:${PORT}:5432" \
  -v fusionpbx-api-prod-pg:/var/lib/postgresql/data \
  postgres:16 >/dev/null

for _ in $(seq 1 60); do
  if docker exec "$CONTAINER" pg_isready -U fusionpbx -d fusionpbx >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "restoring $(date -Is)" > "$STATUS"
FUSIONPBX_PG_CONTAINER="$CONTAINER" "$ROOT/scripts/restore_nightly_dump.sh" "$DUMP"
echo "ready port=$PORT $(date -Is)" | tee "$STATUS"
