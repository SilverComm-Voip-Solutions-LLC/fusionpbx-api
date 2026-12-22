import re
import socket
import uuid
from datetime import UTC, datetime
from typing import Any

from fusionpbx_api.access import writable_domain
from fusionpbx_api.auth import Principal
from fusionpbx_api.db import acquire
from fusionpbx_api.errors import ApiError
from fusionpbx_api.settings import get_settings

PHONE = re.compile(r"^\+?[0-9]{3,20}$")

DESTINATION_SQL = """
select domain_uuid, provider_uuid, user_uuid, group_uuid
from v_destinations
where provider_uuid is not null
  and destination_enabled = true
  and (
    coalesce(destination_prefix, '') || coalesce(destination_area_code, '') || coalesce(destination_number, '') = $1
    or coalesce(destination_trunk_prefix, '') || coalesce(destination_area_code, '') || coalesce(destination_number, '') = $1
    or coalesce(destination_prefix, '') || coalesce(destination_number, '') = $1
    or '+' || coalesce(destination_prefix, '') || coalesce(destination_number, '') = $1
    or '+' || coalesce(destination_prefix, '') || coalesce(destination_area_code, '') || coalesce(destination_number, '') = $1
    or coalesce(destination_area_code, '') || coalesce(destination_number, '') = $1
    or destination_number = $1
  )
  and domain_uuid = $2
limit 1
"""


def clean_number(value: str | None, name: str) -> str:
    number = re.sub(r"[^+0-9]", "", value or "")
    if not PHONE.match(number):
        raise ApiError(400, f"Invalid {name}")
    return number


def format_number(pattern: str, number: str) -> str:
    if not pattern:
        return number
    digits = number.removeprefix("+")
    width = pattern.count("x") + pattern.lower().count("r")
    if width != len(digits):
        return number
    out = []
    index = 0
    for char in pattern:
        lower = char.lower()
        if lower == "x":
            out.append(digits[index])
            index += 1
        elif lower == "r":
            index += 1
        else:
            out.append(lower)
    return "".join(out) or number


def queue_hostname() -> str:
    configured = get_settings().message_hostname
    if configured:
        return configured
    return socket.gethostname()


async def require_messages(conn) -> None:
    exists = await conn.fetchval("select to_regclass('public.v_message_queue')")
    if not exists:
        raise ApiError(404, "Messages app is not installed")


async def send_sms(
    principal: Principal,
    message_from: str,
    message_to: str,
    message_text: str,
    domain_uuid: str | None = None,
) -> dict[str, Any]:
    principal.require("message_add")
    if domain_uuid:
        try:
            domain_uuid = str(uuid.UUID(domain_uuid))
        except ValueError as exc:
            raise ApiError(400, "Invalid domain_uuid") from exc
    target_domain = writable_domain(principal, domain_uuid)
    source = clean_number(message_from, "message_from")
    destination = clean_number(message_to, "message_to")
    text = (message_text or "").strip()
    if not text:
        raise ApiError(400, "message_text required")
    async with acquire() as conn:
        await require_messages(conn)
        row = await conn.fetchrow(DESTINATION_SQL, source, target_domain)
        if row is None or row["provider_uuid"] is None:
            raise ApiError(404, "No SMS provider for message_from")
        domain_uuid = str(row["domain_uuid"])
        source, destination = await apply_provider_format(conn, str(row["provider_uuid"]), source, destination)
        queue_uuid = str(uuid.uuid4())
        await conn.execute(
            """
            insert into v_message_queue (
              message_queue_uuid, domain_uuid, provider_uuid, user_uuid, group_uuid,
              hostname, message_type, message_status, message_direction, message_date,
              message_from, message_to, message_text
            ) values (
              $1, $2, $3, $4, $5,
              $6, 'sms', 'waiting', 'outbound', $7,
              $8, $9, $10
            )
            """,
            queue_uuid,
            domain_uuid,
            row["provider_uuid"],
            principal.user_uuid,
            row["group_uuid"],
            queue_hostname(),
            datetime.now(UTC),
            source,
            destination,
            text,
        )
    return {
        "message_queue_uuid": queue_uuid,
        "domain_uuid": domain_uuid,
        "message_from": source,
        "message_to": destination,
        "message_status": "waiting",
        "message_direction": "outbound",
    }


async def apply_provider_format(conn, provider_uuid: str, source: str, destination: str) -> tuple[str, str]:
    exists = await conn.fetchval("select to_regclass('public.v_provider_settings')")
    if not exists:
        return source, destination
    rows = await conn.fetch(
        """
        select provider_setting_name, provider_setting_value
        from v_provider_settings
        where provider_uuid = $1
          and provider_setting_category = 'outbound'
          and provider_setting_subcategory = 'format'
          and provider_setting_enabled = true
        """,
        provider_uuid,
    )
    for row in rows:
        if row["provider_setting_name"] == "message_from":
            source = format_number(row["provider_setting_value"] or "", source)
        if row["provider_setting_name"] == "message_to":
            destination = format_number(row["provider_setting_value"] or "", destination)
    return source, destination


def inbound_event(row: dict[str, Any]) -> dict[str, str]:
    domain_name = str(row.get("domain_name") or "")
    fields = {
        "Event-Name": "CUSTOM",
        "Event-Subclass": "messages::inbound",
        "Caller-Context": domain_name,
        "variable_domain_name": domain_name,
        "domain_name": domain_name,
    }
    for key in (
        "message_uuid",
        "domain_uuid",
        "provider_uuid",
        "user_uuid",
        "group_uuid",
        "contact_uuid",
        "message_type",
        "message_direction",
        "message_date",
        "message_from",
        "message_to",
        "message_text",
    ):
        value = row.get(key)
        fields[key] = "" if value is None else str(value)
    return fields
