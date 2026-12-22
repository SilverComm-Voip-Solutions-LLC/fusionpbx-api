import asyncio
import configparser
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from fusionpbx_api.db import acquire, connect, disconnect
from fusionpbx_api.messages import inbound_event
from fusionpbx_api.settings import get_settings


def load_subscriptions(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    parser = configparser.ConfigParser()
    parser.read_string("[default]\n" + path.read_text())
    found: dict[str, dict[str, str]] = {}
    for key, value in parser.items("default"):
        parts = key.split(".")
        if len(parts) == 3 and parts[0] == "event":
            found.setdefault(parts[1], {})[parts[2]] = value.strip().strip("'\"")
    return [found[index] for index in sorted(found, key=lambda item: int(item) if item.isdigit() else item)]


def event_fields(raw: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip()
    return fields


def event_domain(fields: dict[str, str]) -> set[str]:
    return {
        fields.get("variable_domain_name", ""),
        fields.get("Caller-Context", ""),
        fields.get("variable_sip_auth_realm", ""),
    }


def matches(subscription: dict[str, Any], fields: dict[str, str]) -> bool:
    event_name = subscription.get("event_name") or subscription.get("api_event_name") or ""
    if event_name and event_name != fields.get("Event-Name"):
        return False
    subclass = subscription.get("event_subclass") or subscription.get("api_event_subclass") or ""
    if subclass and subclass != fields.get("Event-Subclass", ""):
        return False
    domain = subscription.get("domain_name", "")
    if domain and domain not in event_domain(fields):
        return False
    return bool(subscription.get("url") or subscription.get("api_event_url"))


def render_body(subscription: dict[str, Any], fields: dict[str, str]) -> tuple[str | None, dict[str, str] | None, str]:
    content_type = str(subscription.get("api_event_content_type") or "application/json")
    template = subscription.get("api_event_content_template") or ""
    if template:
        body = str(template)
        for key, value in fields.items():
            body = body.replace("{" + key + "}", value).replace("${" + key + "}", value)
        return body, None, content_type
    if "application/x-www-form-urlencoded" in content_type:
        return urlencode(fields), None, content_type
    return None, fields, content_type


async def load_database_subscriptions() -> list[dict[str, Any]]:
    async with acquire() as conn:
        exists = await conn.fetchval("select to_regclass('public.v_api_events')")
        if not exists:
            return []
        rows = await conn.fetch(
            """
            select e.*, d.domain_name
            from v_api_events e
            left join v_domains d on d.domain_uuid = e.domain_uuid
            where e.api_event_enabled is null or e.api_event_enabled = true
            """
        )
        headers = await conn.fetch(
            """
            select api_event_uuid, event_header_key, event_header_value
            from v_api_event_headers
            where event_header_enabled is null or event_header_enabled = true
            """
        )
    grouped: dict[str, list[tuple[str, str]]] = {}
    for header in headers:
        if header["event_header_key"]:
            grouped.setdefault(str(header["api_event_uuid"]), []).append(
                (header["event_header_key"], header["event_header_value"] or "")
            )
    found = []
    for row in rows:
        item = dict(row)
        item["headers"] = grouped.get(str(row["api_event_uuid"]), [])
        found.append(item)
    return found


async def deliver(subscriptions: list[dict[str, Any]], fields: dict[str, str]) -> None:
    async with httpx.AsyncClient(timeout=10.0, verify=False) as client:
        for subscription in subscriptions:
            if not matches(subscription, fields):
                continue
            url = subscription.get("url") or subscription.get("api_event_url")
            method = str(subscription.get("api_event_http_method") or "POST").upper()
            body, json_body, content_type = render_body(subscription, fields)
            headers = {"Content-Type": content_type}
            for key, value in subscription.get("headers") or []:
                headers[str(key)] = str(value)
            auth = None
            username = subscription.get("api_event_http_auth_username")
            password = subscription.get("api_event_http_auth_password")
            if username:
                auth = (str(username), str(password or ""))
            try:
                if json_body is not None and method != "GET":
                    await client.request(method, url, json=json_body, headers=headers, auth=auth)
                elif method == "GET":
                    await client.request(method, url, params=fields, headers=headers, auth=auth)
                else:
                    await client.request(method, url, content=body or "", headers=headers, auth=auth)
            except httpx.HTTPError:
                continue


async def current_subscriptions(conf_path: Path) -> list[dict[str, Any]]:
    subscriptions: list[dict[str, Any]] = list(load_subscriptions(conf_path))
    subscriptions.extend(await load_database_subscriptions())
    return subscriptions


def load_cursor(path: Path) -> tuple[datetime, str] | None:
    if not path.is_file():
        return None
    parts = path.read_text().strip().split(" ", 1)
    if len(parts) != 2:
        return None
    return datetime.fromisoformat(parts[0]), parts[1]


def save_cursor(path: Path, stamp: datetime, message_uuid: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{stamp.isoformat()} {message_uuid}\n")


async def poll_inbound_messages(
    subscriptions: list[dict[str, Any]],
    cursor: tuple[datetime, str] | None,
) -> tuple[datetime, str] | None:
    async with acquire() as conn:
        exists = await conn.fetchval("select to_regclass('public.v_messages')")
        if not exists:
            return cursor
        if cursor is None:
            latest = await conn.fetchrow(
                """
                select coalesce(insert_date, message_date) as stamp, message_uuid
                from v_messages
                where message_direction = 'inbound'
                order by coalesce(insert_date, message_date) desc nulls last, message_uuid desc
                limit 1
                """
            )
            if latest and latest["stamp"]:
                return latest["stamp"], str(latest["message_uuid"])
            stamp = await conn.fetchval("select now()")
            return stamp, "00000000-0000-0000-0000-000000000000"
        rows = await conn.fetch(
            """
            select m.*, d.domain_name,
                   coalesce(m.insert_date, m.message_date) as stamp
            from v_messages m
            left join v_domains d on d.domain_uuid = m.domain_uuid
            where m.message_direction = 'inbound'
              and (
                coalesce(m.insert_date, m.message_date) > $1
                or (
                  coalesce(m.insert_date, m.message_date) = $1
                  and m.message_uuid > $2::uuid
                )
              )
            order by coalesce(m.insert_date, m.message_date), m.message_uuid
            limit 100
            """,
            cursor[0],
            cursor[1],
        )
    for row in rows:
        await deliver(subscriptions, inbound_event(dict(row)))
        cursor = (row["stamp"], str(row["message_uuid"]))
    return cursor


async def listen_switch(subscriptions_holder: dict[str, Any]) -> None:
    settings = get_settings()
    host, port, password = settings.switch_event_socket()
    while True:
        try:
            reader, writer = await asyncio.open_connection(host, port)
            await reader.readuntil(b"\n\n")
            writer.write(f"auth {password}\n\n".encode())
            await writer.drain()
            await reader.readuntil(b"\n\n")
            writer.write(b"event plain ALL\n\n")
            await writer.drain()
            while True:
                header = await reader.readuntil(b"\n\n")
                length = 0
                for line in header.decode(errors="replace").splitlines():
                    if line.lower().startswith("content-length:"):
                        length = int(line.split(":", 1)[1].strip())
                body = await reader.readexactly(length) if length else b""
                fields = event_fields(header.decode(errors="replace") + body.decode(errors="replace"))
                if fields.get("Event-Name"):
                    await deliver(subscriptions_holder["subscriptions"], fields)
        except (OSError, asyncio.IncompleteReadError):
            await asyncio.sleep(5)


async def listen() -> None:
    settings = get_settings()
    await connect()
    conf_path = Path(settings.api_conf_path)
    cursor_path = Path(settings.message_cursor_path)
    holder = {"subscriptions": await current_subscriptions(conf_path)}
    cursor = load_cursor(cursor_path)
    switch = asyncio.create_task(listen_switch(holder))
    try:
        while True:
            holder["subscriptions"] = await current_subscriptions(conf_path)
            cursor = await poll_inbound_messages(holder["subscriptions"], cursor)
            if cursor:
                save_cursor(cursor_path, cursor[0], cursor[1])
            await asyncio.sleep(2)
    finally:
        switch.cancel()
        await disconnect()


def run() -> None:
    asyncio.run(listen())
