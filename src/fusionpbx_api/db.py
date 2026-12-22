from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import asyncpg

from fusionpbx_api.settings import get_settings

_pool: asyncpg.Pool | None = None


async def connect() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(get_settings().dsn(), min_size=1, max_size=10)
        async with _pool.acquire() as conn:
            await ensure_api_event_tables(conn)
    return _pool


async def ensure_api_event_tables(conn: asyncpg.Connection) -> None:
    await conn.execute(
        """
        create table if not exists v_api_events (
          api_event_uuid uuid not null,
          domain_uuid uuid,
          api_event_name text,
          api_event_subclass text,
          api_event_url text,
          api_event_http_auth_username text,
          api_event_http_auth_password text,
          api_event_http_auth_method text,
          api_event_http_method text,
          api_event_content_type text,
          api_event_content_template text,
          api_event_enabled boolean,
          api_event_description text,
          insert_date timestamptz,
          insert_user uuid,
          update_date timestamptz,
          update_user uuid,
          primary key (api_event_uuid)
        )
        """
    )
    await conn.execute(
        """
        create table if not exists v_api_event_headers (
          api_event_header_uuid uuid not null,
          domain_uuid uuid,
          api_event_uuid uuid,
          event_header_key text,
          event_header_value text,
          event_header_enabled boolean,
          insert_date timestamptz,
          insert_user uuid,
          update_date timestamptz,
          update_user uuid,
          primary key (api_event_header_uuid)
        )
        """
    )


async def disconnect() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


@asynccontextmanager
async def acquire() -> AsyncIterator[asyncpg.Connection]:
    pool = await connect()
    async with pool.acquire() as conn:
        yield conn


def row_to_dict(row: asyncpg.Record) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in dict(row).items():
        if value is None:
            out[key] = None
        elif hasattr(value, "isoformat"):
            out[key] = value.isoformat()
        else:
            out[key] = str(value) if type(value).__name__ == "UUID" else value
    return out
