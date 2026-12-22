import asyncio
import configparser
from pathlib import Path

import httpx

from fusionpbx_api.esl import EslClient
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


def matches(subscription: dict[str, str], fields: dict[str, str]) -> bool:
    if subscription.get("event_name") and subscription["event_name"] != fields.get("Event-Name"):
        return False
    subclass = subscription.get("event_subclass", "")
    if subclass and subclass != fields.get("Event-Subclass", ""):
        return False
    domain = subscription.get("domain_name", "")
    if domain and domain not in {
        fields.get("variable_domain_name", ""),
        fields.get("Caller-Context", ""),
        fields.get("variable_sip_auth_realm", ""),
    }:
        return False
    return bool(subscription.get("url"))


async def deliver(subscriptions: list[dict[str, str]], fields: dict[str, str]) -> None:
    async with httpx.AsyncClient(timeout=10.0, verify=False) as client:
        for subscription in subscriptions:
            if matches(subscription, fields):
                await client.post(subscription["url"], json=fields)


async def listen() -> None:
    settings = get_settings()
    subscriptions = load_subscriptions(Path(settings.api_conf_path))
    host, port, password = settings.switch_event_socket()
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
            await deliver(subscriptions, fields)


def run() -> None:
    asyncio.run(listen())
