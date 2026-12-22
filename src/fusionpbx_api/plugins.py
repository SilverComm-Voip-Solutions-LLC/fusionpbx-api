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

from fusionpbx_api.access import can_foreign_domain, cdr_limited, require_any
from fusionpbx_api.auth import Principal
from fusionpbx_api.cache import Cache
from fusionpbx_api.db import acquire, row_to_dict
from fusionpbx_api.errors import ApiError
from fusionpbx_api.esl import EslClient
from fusionpbx_api.media import read_bytes, recording_file
from fusionpbx_api.settings import get_settings

TOKEN = re.compile(r"^[A-Za-z0-9_@.*#+,: -]+$")
HOST = re.compile(r"^[A-Za-z0-9_.-]+$")
PROFILE = re.compile(r"^[A-Za-z0-9_]+$")

Plugin = Callable[[Request, Principal], Any]
PLUGINS: dict[str, Plugin] = {}

CONFERENCE_PERMISSIONS = {
    "list": ("conference_interactive_view", "conference_view"),
    "json_list": ("conference_interactive_view", "conference_view"),
    "count": ("conference_interactive_view", "conference_view"),
    "lock": ("conference_interactive_lock",),
    "unlock": ("conference_interactive_lock",),
    "mute": ("conference_interactive_mute",),
    "unmute": ("conference_interactive_mute",),
    "tmute": ("conference_interactive_mute",),
    "kick": ("conference_interactive_kick",),
    "deaf": ("conference_interactive_deaf",),
    "undeaf": ("conference_interactive_deaf",),
    "vmute": ("conference_interactive_mute",),
    "unvmute": ("conference_interactive_mute",),
    "energy": ("conference_interactive_energy",),
}


def plugin(name: str) -> Callable[[Plugin], Plugin]:
    def wrap(fn: Plugin) -> Plugin:
        PLUGINS[name] = fn
        return fn

    return wrap


def ok(name: str, **extra: Any) -> list[dict[str, Any]]:
    body = {"name": name, "message": "OK", "code": "200"}
    body.update(extra)
    return [body]


def require_token(value: str | None, name: str) -> str:
    if not value or not TOKEN.match(value):
        raise ApiError(400, f"Invalid {name}")
    return value


def require_profile(value: str | None) -> str:
    profile = value or "internal"
    if not PROFILE.match(profile):
        raise ApiError(400, "Invalid profile")
    return profile


def esl_command(command: str) -> str:
    try:
        return EslClient().api(command)
    except OSError as exc:
        raise ApiError(503, str(exc)) from exc


async def scoped_domain(request: Request, principal: Principal, all_permission: str | None = None) -> str | None:
    requested = request.query_params.get("domain_uuid")
    if requested == "all":
        if all_permission and principal.can(all_permission):
            return None
        raise ApiError(403, f"Forbidden, does not have the '{all_permission or 'domain_view'}' permission.")
    domain_uuid = requested or principal.domain_uuid
    if domain_uuid != principal.domain_uuid and not can_foreign_domain(principal):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    return domain_uuid


async def domain_name_for(domain_uuid: str) -> str:
    async with acquire() as conn:
        name = await conn.fetchval("select domain_name from v_domains where domain_uuid = $1", domain_uuid)
    if not name:
        raise ApiError(404, "Domain not found")
    return str(name)


def realm_matches(row: dict[str, Any], domain_name: str) -> bool:
    candidates = [
        row.get("sip_auth_realm"),
        row.get("sip-auth-realm"),
        row.get("realm"),
    ]
    user = str(row.get("sip-auth-user") or row.get("user") or row.get("reg_user") or "")
    if "@" in user:
        candidates.append(user.split("@", 1)[1])
    url = str(row.get("url") or "")
    if "@" in url:
        candidates.append(url.rsplit("@", 1)[-1].split(";", 1)[0])
    for candidate in candidates:
        text = str(candidate or "").split(":", 1)[0]
        if text == domain_name:
            return True
    return False


def call_in_domain(row: dict[str, Any], domain_name: str) -> bool:
    keys = (
        "context",
        "domain_name",
        "presence_id",
        "callee_context",
        "caller_context",
        "accountcode",
        "b_context",
    )
    for key in keys:
        value = str(row.get(key) or "")
        if value == domain_name or value.endswith("@" + domain_name):
            return True
    return False


def esl_rows(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        rows = payload.get("rows", [])
        if isinstance(rows, list):
            return [row for row in rows if isinstance(row, dict)]
    return []


@plugin("cache_flush")
@plugin("memcache_flush")
async def cache_flush(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require(request.url.path.rstrip("/").split("/")[-1])
    Cache().flush()
    return ok(request.url.path.rstrip("/").split("/")[-1])


@plugin("reloadxml")
async def reloadxml(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("reloadxml")
    esl_command("reloadxml")
    return ok("reloadxml")


@plugin("reloadacl")
async def reloadacl(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("reloadacl")
    esl_command("reloadacl")
    return ok("reloadacl")


@plugin("sofia_profile_rescan")
async def sofia_profile_rescan(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("sofia_profile_rescan")
    profile = require_profile(request.query_params.get("profile", "internal"))
    esl_command(f"sofia profile {profile} rescan")
    return ok("sofia_profile_rescan")


@plugin("show_registrations")
@plugin("registrations")
async def show_registrations(request: Request, principal: Principal) -> Any:
    require_any(principal, "registration_domain", "registration_all", "show_registrations")
    domain_uuid = await scoped_domain(request, principal, "registration_all")
    raw = esl_command("show registrations as json")
    body = raw.split("\n\n", 1)[-1].strip()
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return []
    rows = esl_rows(data)
    if domain_uuid:
        domain_name = await domain_name_for(domain_uuid)
        rows = [row for row in rows if realm_matches(row, domain_name)]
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


def _filter_live(payload: Any, principal: Principal, domain_name: str | None) -> Any:
    if domain_name is None:
        return payload
    rows = [row for row in esl_rows(payload) if call_in_domain(row, domain_name)]
    if isinstance(payload, dict):
        filtered = dict(payload)
        filtered["rows"] = rows
        filtered["row_count"] = len(rows)
        return filtered
    return rows


@plugin("show_calls")
async def show_calls(request: Request, principal: Principal) -> Any:
    require_any(principal, "call_active_view", "call_active_all", "show_calls")
    requested = request.query_params.get("domain_uuid")
    payload = _esl_json("show calls as json")
    if principal.can("call_active_all") and requested in {None, "", "all"}:
        if requested == "all":
            await scoped_domain(request, principal, "call_active_all")
        return payload
    domain_uuid = await scoped_domain(request, principal, "call_active_all")
    domain_name = await domain_name_for(domain_uuid or principal.domain_uuid)
    return _filter_live(payload, principal, domain_name)


@plugin("show_channels")
async def show_channels(request: Request, principal: Principal) -> Any:
    require_any(principal, "call_active_view", "call_active_all", "show_channels")
    requested = request.query_params.get("domain_uuid")
    payload = _esl_json("show channels as json")
    if principal.can("call_active_all") and requested in {None, "", "all"}:
        return payload
    domain_uuid = await scoped_domain(request, principal, "call_active_all")
    domain_name = await domain_name_for(domain_uuid or principal.domain_uuid)
    return _filter_live(payload, principal, domain_name)


@plugin("show_extensions")
async def show_extensions(request: Request, principal: Principal) -> Any:
    require_any(principal, "show_extensions", "extension_view")
    domain_uuid = await scoped_domain(request, principal, "extension_all")
    async with acquire() as conn:
        if domain_uuid is None:
            rows = await conn.fetch("select * from v_extensions")
        else:
            rows = await conn.fetch("select * from v_extensions where domain_uuid = $1", domain_uuid)
    presented = []
    for row in rows:
        data = row_to_dict(row)
        data.pop("password", None)
        presented.append(data)
    return presented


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


async def require_call_domain(call_uuid: str, principal: Principal) -> None:
    if principal.can("call_active_all"):
        return
    payload = _esl_json("show channels as json")
    domain_name = principal.domain_name or await domain_name_for(principal.domain_uuid)
    for row in esl_rows(payload):
        uuid_value = str(row.get("uuid") or row.get("call_uuid") or row.get("unique_id") or "")
        if uuid_value == call_uuid and call_in_domain(row, domain_name):
            return
    calls = esl_rows(_esl_json("show calls as json"))
    for row in calls:
        ids = {
            str(row.get("uuid") or ""),
            str(row.get("call_uuid") or ""),
            str(row.get("b_uuid") or ""),
        }
        if call_uuid in ids and call_in_domain(row, domain_name):
            return
    raise ApiError(404, "Not found")


@plugin("uuid_transfer")
async def uuid_transfer(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("uuid_transfer")
    call_uuid = require_token(request.query_params.get("uuid"), "uuid")
    destination = require_token(request.query_params.get("destination"), "destination")
    await require_call_domain(call_uuid, principal)
    esl_command(f"uuid_transfer {call_uuid} {destination}")
    return ok("uuid_transfer")


async def _hangup(request: Request, principal: Principal, name: str) -> list[dict[str, Any]]:
    require_any(principal, "call_active_hangup", "hangup", "uuid_kill")
    call_uuid = require_token(request.query_params.get("uuid"), "uuid")
    await require_call_domain(call_uuid, principal)
    esl_command(f"uuid_kill {call_uuid}")
    return ok(name)


@plugin("uuid_kill")
async def uuid_kill(request: Request, principal: Principal) -> list[dict[str, Any]]:
    return await _hangup(request, principal, "uuid_kill")


@plugin("hangup")
async def hangup(request: Request, principal: Principal) -> list[dict[str, Any]]:
    return await _hangup(request, principal, "hangup")


@plugin("originate")
async def originate(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("originate")
    source = require_token(request.query_params.get("extension") or request.query_params.get("source"), "source")
    destination = require_token(request.query_params.get("destination"), "destination")
    domain_uuid = await scoped_domain(request, principal)
    domain_name = await domain_name_for(domain_uuid or principal.domain_uuid)
    extension = source.split("@", 1)[0]
    if "@" in source and source.split("@", 1)[1] != domain_name:
        raise ApiError(403, "Forbidden, extension belongs to another domain.")
    async with acquire() as conn:
        found = await conn.fetchval(
            "select 1 from v_extensions where domain_uuid = $1 and extension = $2",
            domain_uuid or principal.domain_uuid,
            extension,
        )
    if not found:
        raise ApiError(404, "Extension not found")
    target = f"user/{extension}@{domain_name}"
    command = f"originate {target} {destination}"
    if request.query_params.get("auto_answer") == "true":
        command = f"originate {{sip_auto_answer=true}}{target} {destination}"
    raw = esl_command(command)
    return ok("originate", result=raw.strip())


@plugin("gateway")
async def gateway(request: Request, principal: Principal) -> list[dict[str, Any]]:
    principal.require("gateway")
    name = require_token(request.query_params.get("name"), "name")
    action = request.query_params.get("action", "")
    profile = require_profile(request.query_params.get("profile", "external"))
    if action not in {"start", "stop"}:
        raise ApiError(400, "Invalid action")
    esl_command(f"sofia profile {profile} {action} {name}")
    return ok("gateway")


async def _conference_allowed(name: str | None, principal: Principal) -> None:
    if not name or principal.can("domain_view") or "superadmin" in principal.groups:
        if name and "@" in name and not principal.can("domain_view") and "superadmin" not in principal.groups:
            if name.rsplit("@", 1)[-1] != principal.domain_name:
                raise ApiError(404, "Not found")
        return
    domain_name = principal.domain_name
    if "@" in name:
        if name.rsplit("@", 1)[-1] != domain_name:
            raise ApiError(404, "Not found")
        return
    async with acquire() as conn:
        found = await conn.fetchval(
            """
            select 1 from v_conferences
            where domain_uuid = $1 and (conference_name = $2 or conference_extension = $2)
            """,
            principal.domain_uuid,
            name,
        )
    if not found:
        raise ApiError(404, "Not found")


@plugin("conference")
async def conference(request: Request, principal: Principal) -> Any:
    action = request.query_params.get("action", "list")
    permissions = CONFERENCE_PERMISSIONS.get(action)
    if permissions is None:
        raise ApiError(400, "Invalid action")
    require_any(principal, *permissions)
    name = request.query_params.get("name")
    if action not in {"list", "json_list", "count"}:
        await _conference_allowed(name, principal)
    parts = ["conference"]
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
    if action in {"list", "json_list", "count"} and not principal.can("domain_view"):
        return _conference_domain_result(action, body, principal.domain_name)
    if action == "json_list":
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return {"raw": body}
    return ok("conference", result=body)


def _conference_domain_result(action: str, body: str, domain_name: str) -> Any:
    if action == "json_list":
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            return {"raw": body}
        if isinstance(payload, list):
            return [item for item in payload if domain_name in json.dumps(item)]
        return payload
    lines = [line for line in body.splitlines() if domain_name in line or not line.strip()]
    return ok("conference", result="\n".join(lines))


@plugin("callcenter_config")
async def callcenter_config(request: Request, principal: Principal) -> Any:
    principal.require("callcenter_config")
    target = request.query_params.get("target", "")
    action = request.query_params.get("action", "")
    if target not in {"agent", "queue", "tier"} or action not in {"list", "add", "del", "reload", "set", "get"}:
        raise ApiError(400, "Invalid call center command")
    if not principal.can("domain_view"):
        for key in ("agent_name", "queue_name"):
            value = request.query_params.get(key)
            if value and not value.endswith("@" + principal.domain_name):
                raise ApiError(403, "Forbidden, call center name must include the domain.")
        if action == "list" and target in {"agent", "queue"}:
            raise ApiError(403, "Forbidden, list is not limited to one domain.")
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


def user_enabled(value: Any) -> bool:
    if value is False:
        return False
    return str(value).strip().lower() not in {"false", "f", "0"}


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
                select u.user_uuid, u.password, u.salt, u.api_key, u.user_enabled
                from v_users u
                join v_domains d on d.domain_uuid = u.domain_uuid
                where u.username = $1 and d.domain_name = $2
                """,
                username,
                domain_name,
            )
        else:
            users = await conn.fetch(
                "select user_uuid, password, salt, api_key, user_enabled from v_users where username = $1",
                username,
            )
            user = users[0] if len(users) == 1 else None
        if (
            user is None
            or not user_enabled(user["user_enabled"])
            or not password_matches(password, user["password"] or "", user["salt"])
        ):
            raise ApiError(401, "Unauthorized")
        key = user["api_key"]
        if not key:
            key = secrets.token_hex(16)
            await conn.execute("update v_users set api_key = $1 where user_uuid = $2", key, user["user_uuid"])
    return ok("api_key", result=key)


@plugin("get_destinations")
async def get_destinations(request: Request, principal: Principal) -> dict[str, list[dict[str, Any]]]:
    principal.require("get_destinations")
    domain_uuid = await scoped_domain(request, principal)
    if domain_uuid is None:
        domain_uuid = principal.domain_uuid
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
    domain_uuid = data.get("domain_uuid")
    if not domain_uuid or (str(domain_uuid) != principal.domain_uuid and not can_foreign_domain(principal)):
        raise ApiError(404, "Not found")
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
    require_any(principal, "xml_cdr_recording_download", "call_recording")
    record_uuid = request.query_params.get("uuid", "")
    async with acquire() as conn:
        row = await conn.fetchrow("select * from v_xml_cdr where xml_cdr_uuid = $1", record_uuid)
    if row is None:
        raise ApiError(404, "Not found")
    data = row_to_dict(row)
    domain_uuid = data.get("domain_uuid")
    if not domain_uuid or (str(domain_uuid) != principal.domain_uuid and not can_foreign_domain(principal) and not principal.can("xml_cdr_all")):
        raise ApiError(404, "Not found")
    if cdr_limited(principal) and str(data.get("extension_uuid") or "") not in principal.extension_uuids:
        raise ApiError(404, "Not found")
    path = recording_file(data.get("record_path"), data.get("record_name"))
    payload = path.read_bytes() if path else None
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
        if domain_uuid == "all" or not domain_uuid:
            if domain_uuid == "all" or principal.can("domain_view"):
                if domain_uuid == "all" and not principal.can("domain_view"):
                    raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
                if not domain_uuid and not principal.can("domain_view"):
                    await seed_domain_dialplans(principal.domain_uuid)
                    return ok("upgrade")
                async with acquire() as conn:
                    domains = await conn.fetch("select domain_uuid from v_domains")
                for row in domains:
                    await seed_domain_dialplans(str(row["domain_uuid"]))
            else:
                await seed_domain_dialplans(principal.domain_uuid)
        else:
            if domain_uuid != principal.domain_uuid and not can_foreign_domain(principal):
                raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
            await seed_domain_dialplans(domain_uuid)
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


async def _device_target(request: Request, principal: Principal) -> tuple[str, str, str, str]:
    domain_uuid = await scoped_domain(request, principal)
    domain_uuid = domain_uuid or principal.domain_uuid
    domain_name = await domain_name_for(domain_uuid)
    device_uuid = request.query_params.get("device_uuid") or request.query_params.get("uuid")
    mac = (
        request.query_params.get("mac")
        or request.query_params.get("device_mac_address")
        or request.query_params.get("device_address")
    )
    extension = request.query_params.get("extension") or request.query_params.get("user")
    async with acquire() as conn:
        device = None
        if device_uuid:
            device = await conn.fetchrow(
                "select * from v_devices where device_uuid = $1 and domain_uuid = $2",
                device_uuid,
                domain_uuid,
            )
        elif mac:
            device = await conn.fetchrow(
                "select * from v_devices where domain_uuid = $1 and device_address = $2",
                domain_uuid,
                mac,
            )
        line = None
        if device:
            line = await conn.fetchrow(
                """
                select user_id from v_device_lines
                where device_uuid = $1 and domain_uuid = $2 and user_id is not null
                order by line_number
                limit 1
                """,
                device["device_uuid"],
                domain_uuid,
            )
        user = extension or (line["user_id"] if line else None)
        if not user:
            raise ApiError(404, "Device line not found")
        found = await conn.fetchval(
            "select 1 from v_extensions where domain_uuid = $1 and extension = $2",
            domain_uuid,
            user,
        )
        if not found:
            raise ApiError(404, "Extension not found")
        vendor = ""
        if device and device["device_vendor"]:
            vendor = str(device["device_vendor"])
    registration = _registration_for(user, domain_name)
    profile = "internal"
    host = ""
    if registration:
        profile = str(registration.get("profile") or registration.get("sip_profile") or "internal").split("-", 1)[0] or "internal"
        host = str(registration.get("network-ip") or registration.get("network_ip") or "")
        vendor = vendor or _vendor_from_agent(str(registration.get("agent") or ""))
    if not PROFILE.match(profile):
        profile = "internal"
    user_token = require_token(f"{user}@{domain_name}", "user")
    vendor_token = vendor if vendor and HOST.match(vendor) else "unknown"
    host_token = host if host and HOST.match(host) else ""
    return profile, user_token, vendor_token, host_token


def _registration_for(user: str, domain_name: str) -> dict[str, Any] | None:
    try:
        raw = EslClient().api("show registrations as json")
    except OSError as exc:
        raise ApiError(503, str(exc)) from exc
    body = raw.split("\n\n", 1)[-1].strip()
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return None
    for row in esl_rows(data):
        presented = present_registration(row)
        if presented.get("sip-auth-user") == user and realm_matches(row, domain_name):
            return row
    return None


def _vendor_from_agent(agent: str) -> str:
    text = agent.lower()
    for vendor in ("yealink", "polycom", "grandstream", "cisco", "fanvil", "htek", "snom", "aastra"):
        if vendor in text:
            return vendor
    return ""


async def _notify_device(request: Request, principal: Principal, action: str, permission: str) -> list[dict[str, Any]]:
    principal.require(permission)
    profile, user, vendor, host = await _device_target(request, principal)
    if action == "check_sync":
        command = f"lua app.lua event_notify {profile} check_sync {user} {vendor}"
        if host:
            command = f"{command} {host}"
    else:
        if not host:
            raise ApiError(404, "Phone is not registered")
        command = f"lua app.lua event_notify {profile} reboot {user} {vendor} {host}"
    raw = esl_command(command)
    return ok(permission, result=raw.strip())


@plugin("message_send")
async def message_send(request: Request, principal: Principal) -> list[dict[str, Any]]:
    from fusionpbx_api.messages import send_sms

    queued = await send_sms(
        principal,
        request.query_params.get("message_from") or request.query_params.get("from") or "",
        request.query_params.get("message_to") or request.query_params.get("to") or "",
        request.query_params.get("message_text") or request.query_params.get("text") or "",
        request.query_params.get("domain_uuid"),
    )
    return ok("message_send", **queued)


@plugin("device_provision")
async def device_provision(request: Request, principal: Principal) -> list[dict[str, Any]]:
    return await _notify_device(request, principal, "check_sync", "device_provision")


@plugin("device_reboot")
async def device_reboot(request: Request, principal: Principal) -> list[dict[str, Any]]:
    return await _notify_device(request, principal, "reboot", "device_reboot")


def _esl_json(command: str) -> Any:
    raw = esl_command(command)
    body = raw.split("\n\n", 1)[-1].strip()
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return {"raw": body}
