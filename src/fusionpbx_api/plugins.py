import base64
import hashlib
import hmac
import json
import re
import secrets
from pathlib import Path
from typing import Any, Callable

from fastapi import Request
from fastapi.responses import Response

from fusionpbx_api.auth import Principal
from fusionpbx_api.cache import Cache
from fusionpbx_api.db import acquire, row_to_dict
from fusionpbx_api.errors import ApiError
from fusionpbx_api.esl import EslClient
from fusionpbx_api.media import read_bytes
from fusionpbx_api.settings import get_settings

TOKEN = re.compile(r"^[A-Za-z0-9_@.*#+,: -]+$")

Plugin = Callable[[Request, Principal], Any]
PLUGINS: dict[str, Plugin] = {}


def plugin(name: str) -> Callable[[Plugin], Plugin]:
    def wrap(fn: Plugin) -> Plugin:
        PLUGINS[name] = fn
        return fn

    return wrap


def ok(name: str, **extra: Any) -> list[dict[str, Any]]:
    body = {"name": name, "message": "OK", "code": "200"}
    body.update(extra)
    return [body]


@plugin("cache_flush")
@plugin("memcache_flush")
async def cache_flush(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require(request.url.path.rstrip("/").split("/")[-1])
    Cache().flush()
    return ok(request.url.path.rstrip("/").split("/")[-1])


@plugin("reloadxml")
async def reloadxml(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("reloadxml")
    try:
        EslClient().api("reloadxml")
    except OSError as exc:
        raise ApiError(503, str(exc)) from exc
    return ok("reloadxml")


@plugin("reloadacl")
async def reloadacl(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("reloadacl")
    try:
        EslClient().api("reloadacl")
    except OSError as exc:
        raise ApiError(503, str(exc)) from exc
    return ok("reloadacl")


@plugin("sofia_profile_rescan")
async def sofia_profile_rescan(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("sofia_profile_rescan")
    profile = request.query_params.get("profile", "internal")
    try:
        EslClient().api(f"sofia profile {profile} rescan")
    except OSError as exc:
        raise ApiError(503, str(exc)) from exc
    return ok("sofia_profile_rescan")


@plugin("show_registrations")
async def show_registrations(request: Request, principal: Principal) -> Any:
    principal.require("show_registrations")
    try:
        raw = EslClient().api("show registrations as json")
    except OSError as exc:
        raise ApiError(503, str(exc)) from exc
    body = raw.split("\n\n", 1)[-1].strip()
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return []
    rows = data.get("rows", data if isinstance(data, list) else [])
    domain_uuid = request.query_params.get("domain_uuid") or principal.domain_uuid
    if domain_uuid == "all":
        principal.require("domain_view")
    else:
        if domain_uuid != principal.domain_uuid:
            principal.require("domain_view")
        async with acquire() as conn:
            domain = await conn.fetchval("select domain_name from v_domains where domain_uuid = $1", domain_uuid)
        if domain:
            rows = [
                row
                for row in rows
                if domain in str(row.get("sip_auth_realm", ""))
                or domain in str(row.get("sip-auth-realm", ""))
                or domain in str(row.get("realm", ""))
                or domain in str(row.get("url", ""))
            ]
    return [present_registration(row) for row in rows]


def present_registration(row: dict[str, Any]) -> dict[str, Any]:
    user = str(row.get("sip-auth-user") or row.get("sip_auth_user") or row.get("reg_user") or row.get("user") or "")
    extension = user.split("@", 1)[0]
    presented = dict(row)
    presented["sip-auth-user"] = extension
    presented["user"] = user or extension
    presented["agent"] = row.get("agent")
    presented["network-ip"] = row.get("network-ip") or row.get("network_ip")
    presented["network-port"] = row.get("network-port") or row.get("network_port")
    presented["lan-ip"] = row.get("lan-ip") or row.get("lan_ip")
    presented["status"] = row.get("status_short") or row.get("status")
    return presented


@plugin("show_calls")
async def show_calls(request: Request, principal: Principal) -> Any:
    principal.require("show_calls")
    return _esl_json("show calls as json")


@plugin("show_channels")
async def show_channels(request: Request, principal: Principal) -> Any:
    principal.require("show_channels")
    return _esl_json("show channels as json")


@plugin("show_extensions")
async def show_extensions(request: Request, principal: Principal) -> Any:
    principal.require("show_extensions")
    domain_uuid = request.query_params.get("domain_uuid") or principal.domain_uuid
    async with acquire() as conn:
        rows = await conn.fetch("select * from v_extensions where domain_uuid = $1", domain_uuid)
    return [row_to_dict(row) for row in rows]


@plugin("md5")
async def md5(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("md5")
    value = request.query_params.get("string", "")
    digest = hashlib.md5(value.encode()).hexdigest()
    return ok("md5", string=value, result=digest)


@plugin("uuid")
async def uuid_plugin(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("uuid")
    import uuid

    return ok("uuid", result=str(uuid.uuid4()))


def require_token(value: str | None, name: str) -> str:
    if not value or not TOKEN.match(value):
        raise ApiError(400, f"Invalid {name}")
    return value


def esl_command(command: str) -> str:
    try:
        return EslClient().api(command)
    except OSError as exc:
        raise ApiError(503, str(exc)) from exc


@plugin("uuid_transfer")
async def uuid_transfer(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("uuid_transfer")
    call_uuid = require_token(request.query_params.get("uuid"), "uuid")
    destination = require_token(request.query_params.get("destination"), "destination")
    esl_command(f"uuid_transfer {call_uuid} {destination}")
    return ok("uuid_transfer")


@plugin("uuid_kill")
async def uuid_kill(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("uuid_kill")
    call_uuid = require_token(request.query_params.get("uuid"), "uuid")
    esl_command(f"uuid_kill {call_uuid}")
    return ok("uuid_kill")


@plugin("originate")
async def originate(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("originate")
    source = require_token(request.query_params.get("extension") or request.query_params.get("source"), "source")
    destination = require_token(request.query_params.get("destination"), "destination")
    command = f"originate user/{source} {destination}"
    if request.query_params.get("auto_answer") == "true":
        command = f"originate {{sip_auto_answer=true}}user/{source} {destination}"
    raw = esl_command(command)
    return ok("originate", result=raw.strip())


@plugin("gateway")
async def gateway(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("gateway")
    name = require_token(request.query_params.get("name"), "name")
    action = request.query_params.get("action", "")
    profile = require_token(request.query_params.get("profile", "external"), "profile")
    if action not in {"start", "stop"}:
        raise ApiError(400, "Invalid action")
    esl_command(f"sofia profile {profile} {action} {name}")
    return ok("gateway")


@plugin("conference")
async def conference(request: Request, principal: Principal) -> Any:
    principal.require("conference_view")
    action = request.query_params.get("action", "list")
    allowed = {
        "list", "json_list", "count", "lock", "unlock", "mute", "unmute", "kick",
        "deaf", "undeaf", "tmute", "vmute", "unvmute", "energy",
    }
    if action not in allowed:
        raise ApiError(400, "Invalid action")
    parts = ["conference"]
    name = request.query_params.get("name")
    if name:
        parts.append(require_token(name, "name"))
    parts.append(action)
    sub_action = request.query_params.get("sub_action")
    member_id = request.query_params.get("member_id")
    if sub_action:
        parts.append(require_token(sub_action, "sub_action"))
    elif member_id:
        parts.append(require_token(member_id, "member_id"))
    raw = esl_command(" ".join(parts))
    body = raw.split("\n\n", 1)[-1].strip()
    if action == "json_list":
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return {"raw": body}
    return ok("conference", result=body)


@plugin("callcenter_config")
async def callcenter_config(request: Request, principal: Principal) -> Any:
    principal.require("callcenter_config")
    target = request.query_params.get("target", "")
    action = request.query_params.get("action", "")
    if target not in {"agent", "queue", "tier"} or action not in {"list", "add", "del", "reload", "set", "get"}:
        raise ApiError(400, "Invalid call center command")
    parts = ["callcenter_config", target, action]
    for key in ("sub_action", "agent_name", "queue_name", "status", "state", "value"):
        value = request.query_params.get(key)
        if value:
            parts.append(require_token(value, key))
    raw = esl_command(" ".join(parts))
    return ok("callcenter_config", result=raw.split("\n\n", 1)[-1].strip())


@plugin("theme")
async def theme(request: Request, principal: Principal) -> dict[str, Any]:
    principal.require("theme")
    async with acquire() as conn:
        rows = await conn.fetch(
            """
            select default_setting_subcategory, default_setting_value
            from v_default_settings
            where default_setting_category = 'theme'
              and (default_setting_enabled is null or default_setting_enabled = true)
            """
        )
    return {row["default_setting_subcategory"]: row["default_setting_value"] for row in rows}


@plugin("device_templates")
async def device_templates(request: Request, principal: Principal) -> dict[str, list[str]]:
    principal.require("device_templates")
    root = Path(get_settings().template_dir)
    if not root.is_dir():
        return {"device_templates": []}
    names = sorted(path.name for path in root.iterdir() if path.is_dir())
    return {"device_templates": names}


def password_matches(password: str, stored: str, salt: str | None) -> bool:
    if stored.startswith(("$2a$", "$2b$", "$2y$")):
        import bcrypt

        normalized = stored.replace("$2y$", "$2b$", 1).encode()
        return bcrypt.checkpw(password.encode(), normalized)
    digest = hashlib.md5(f"{salt or ''}{password}".encode()).hexdigest()
    return hmac.compare_digest(digest, stored)


@plugin("api_key")
async def api_key(request: Request, principal: Principal) -> list[dict[str, Any]]:
    if principal.user_uuid:
        principal.require("api_key")
    username = request.query_params.get("username", "")
    password = request.query_params.get("password", "")
    domain_name = request.query_params.get("domain_name")
    async with acquire() as conn:
        if domain_name:
            user = await conn.fetchrow(
                """
                select u.user_uuid, u.password, u.salt, u.api_key
                from v_users u
                join v_domains d on d.domain_uuid = u.domain_uuid
                where u.username = $1 and d.domain_name = $2
                """,
                username,
                domain_name,
            )
        else:
            users = await conn.fetch(
                "select user_uuid, password, salt, api_key from v_users where username = $1",
                username,
            )
            user = users[0] if len(users) == 1 else None
        if user is None or not password_matches(password, user["password"] or "", user["salt"]):
            raise ApiError(401, "Unauthorized")
        key = user["api_key"]
        if not key:
            key = secrets.token_hex(16)
            await conn.execute("update v_users set api_key = $1 where user_uuid = $2", key, user["user_uuid"])
    return ok("api_key", result=key)


@plugin("get_destinations")
async def get_destinations(request: Request, principal: Principal) -> dict[str, list[dict[str, Any]]]:
    principal.require("get_destinations")
    domain_uuid = request.query_params.get("domain_uuid") or principal.domain_uuid
    kind = request.query_params.get("type", "")
    found: list[dict[str, Any]] = []
    queries = {
        "extension": "select extension as destination, effective_caller_id_name as name from v_extensions where domain_uuid = $1 and enabled = true",
        "ivr": "select ivr_menu_extension as destination, ivr_menu_name as name from v_ivr_menus where domain_uuid = $1 and ivr_menu_enabled = true",
        "ring_group": "select ring_group_extension as destination, ring_group_name as name from v_ring_groups where domain_uuid = $1 and ring_group_enabled = true",
        "call_flow": "select call_flow_extension as destination, call_flow_name as name from v_call_flows where domain_uuid = $1 and call_flow_enabled = true",
        "conference": "select conference_extension as destination, conference_name as name from v_conferences where domain_uuid = $1 and conference_enabled = true",
    }
    async with acquire() as conn:
        for label, sql in queries.items():
            if kind == "ivr" and label != "ivr":
                continue
            if kind == "dialplan" and label == "ivr":
                continue
            for row in await conn.fetch(sql, domain_uuid):
                found.append({"type": label, "destination": row["destination"], "name": row["name"]})
    return {"destinations": found}


async def _file_payload(table: str, key: str, uuid_value: str, principal: Principal, encoded_key: str, filename_key: str | None) -> bytes:
    async with acquire() as conn:
        row = await conn.fetchrow(f"select * from {table} where {key} = $1", uuid_value)
    if row is None:
        raise ApiError(404, "Not found")
    data = row_to_dict(row)
    if data.get("domain_uuid") and str(data["domain_uuid"]) != principal.domain_uuid and not principal.can("domain_view"):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    payload = read_bytes(data, filename_key, data.get(encoded_key))
    if payload is None:
        raise ApiError(404, "File not found")
    return payload


@plugin("get_fax")
async def get_fax(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("get_fax")
    payload = await _file_payload("v_fax_files", "fax_file_uuid", request.query_params.get("uuid", ""), principal, "fax_base64", "fax_file_path")
    return ok("get_fax", result=base64.b64encode(payload).decode())


@plugin("get_recording")
async def get_recording(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("get_recording")
    payload = await _file_payload("v_recordings", "recording_uuid", request.query_params.get("uuid", ""), principal, "recording_base64", "recording_filename")
    return ok("get_recording", result=base64.b64encode(payload).decode())


@plugin("get_voicemail")
async def get_voicemail(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("get_voicemail")
    payload = await _file_payload(
        "v_voicemail_messages",
        "voicemail_message_uuid",
        request.query_params.get("uuid", ""),
        principal,
        "message_base64",
        None,
    )
    return ok("get_voicemail", result=base64.b64encode(payload).decode())


@plugin("call_recording")
async def call_recording(request: Request, principal: Principal) -> Any:
    principal.require("call_recording")
    record_uuid = request.query_params.get("uuid", "")
    async with acquire() as conn:
        row = await conn.fetchrow("select * from v_xml_cdr where xml_cdr_uuid = $1", record_uuid)
    if row is None:
        raise ApiError(404, "Not found")
    data = row_to_dict(row)
    if data.get("domain_uuid") and str(data["domain_uuid"]) != principal.domain_uuid and not principal.can("domain_view"):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    path = None
    if data.get("record_path") and data.get("record_name"):
        path = Path(str(data["record_path"])) / str(data["record_name"])
    payload = path.read_bytes() if path and path.is_file() else None
    if payload is None:
        raise ApiError(404, "File not found")
    if request.query_params.get("type", "binary") == "base64":
        return ok("call_recording", result=base64.b64encode(payload).decode())
    return Response(content=payload, media_type="application/octet-stream")


@plugin("upgrade")
async def upgrade(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("upgrade")
    domain_uuid = request.query_params.get("domain_uuid")
    action = request.query_params.get("action", "").replace("+", " ")
    if "schema" in action:
        principal.require("upgrade_schema")
        async with acquire() as conn:
            await conn.fetchval("select 1")
        return ok("upgrade")
    if action in {"", "dialplans"} or "dialplan" in action:
        principal.require("dialplan_edit")
        if domain_uuid:
            if domain_uuid != principal.domain_uuid:
                principal.require("domain_view")
            await seed_domain_dialplans(domain_uuid)
        else:
            async with acquire() as conn:
                domains = await conn.fetch("select domain_uuid from v_domains")
            for row in domains:
                await seed_domain_dialplans(str(row["domain_uuid"]))
    return ok("upgrade")


async def seed_domain_dialplans(domain_uuid: str) -> None:
    async with acquire() as conn:
        domain = await conn.fetchrow("select domain_name from v_domains where domain_uuid = $1", domain_uuid)
        if domain is None:
            raise ApiError(404, "Domain not found")
        existing = await conn.fetchval("select count(*) from v_dialplans where domain_uuid = $1", domain_uuid)
        if existing:
            return
        templates = await conn.fetch("select * from v_dialplans where domain_uuid is null")
        for template in templates:
            row = row_to_dict(template)
            import uuid

            old_uuid = row["dialplan_uuid"]
            new_uuid = str(uuid.uuid4())
            row["dialplan_uuid"] = new_uuid
            row["domain_uuid"] = domain_uuid
            for field in ("dialplan_xml", "dialplan_context", "dialplan_name"):
                if row.get(field):
                    row[field] = str(row[field]).replace("${domain_name}", domain["domain_name"])
            columns = [key for key in row if row[key] is not None]
            placeholders = ", ".join(f"${i}" for i in range(1, len(columns) + 1))
            await conn.execute(
                f"insert into v_dialplans ({', '.join(columns)}) values ({placeholders})",
                *[row[column] for column in columns],
            )
            details = await conn.fetch(
                "select * from v_dialplan_details where dialplan_uuid = $1",
                old_uuid,
            )
            for detail in details:
                item = row_to_dict(detail)
                item["dialplan_detail_uuid"] = str(uuid.uuid4())
                item["dialplan_uuid"] = new_uuid
                item["domain_uuid"] = domain_uuid
                detail_columns = [key for key in item if item[key] is not None]
                detail_placeholders = ", ".join(f"${i}" for i in range(1, len(detail_columns) + 1))
                await conn.execute(
                    f"insert into v_dialplan_details ({', '.join(detail_columns)}) values ({detail_placeholders})",
                    *[item[column] for column in detail_columns],
                )
        Cache().delete(f"dialplan:{domain['domain_name']}")


def _esl_json(command: str) -> Any:
    try:
        raw = EslClient().api(command)
    except OSError as exc:
        raise ApiError(503, str(exc)) from exc
    body = raw.split("\n\n", 1)[-1].strip()
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return {"raw": body}
