#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DUMP="${1:-}"
CONTAINER="${FUSIONPBX_PG_CONTAINER:-docker-postgres-1}"

if [[ -z "$DUMP" || ! -f "$DUMP" ]]; then
  echo "usage: restore_nightly_dump.sh /path/to/fusionpbx_pgsql_YYYY-MM-DD.sql" >&2
  exit 2
fi

docker exec "$CONTAINER" psql -U fusionpbx -d fusionpbx -v ON_ERROR_STOP=1 -c "drop schema if exists public cascade; create schema public; grant all on schema public to fusionpbx; grant all on schema public to public;"

docker exec -i "$CONTAINER" pg_restore --no-owner --role=fusionpbx --dbname=fusionpbx < "$DUMP"

docker exec "$CONTAINER" psql -U fusionpbx -d fusionpbx -v ON_ERROR_STOP=1 <<'SQL'
do $$
declare
  enabled_type text;
begin
  select data_type into enabled_type
  from information_schema.columns
  where table_schema = 'public' and table_name = 'v_gateways' and column_name = 'enabled';
  if enabled_type is null then
    raise exception 'v_gateways.enabled is missing';
  end if;
  if enabled_type = 'boolean' then
    update v_gateways set enabled = false;
  else
    update v_gateways set enabled = 'false';
  end if;
end $$;
SQL

enabled="$(docker exec "$CONTAINER" psql -U fusionpbx -d fusionpbx -Atc "select count(*) from v_gateways where enabled::text in ('true','t','1')")"
total="$(docker exec "$CONTAINER" psql -U fusionpbx -d fusionpbx -Atc "select count(*) from v_gateways")"
echo "gateways_total=$total gateways_enabled=$enabled"
if [[ "$enabled" != "0" ]]; then
  echo "refusing to continue: enabled gateways remain" >&2
  exit 1
fi
