"""Time conditions stored as FusionPBX dialplans."""

from __future__ import annotations

import uuid
from typing import Any

import asyncpg

from fusionpbx_api.access import (
    can_all_domains,
    can_foreign_domain,
    row_visible,
    writable_domain,
)
from fusionpbx_api.app_dialplans import delete_linked_dialplan, domain_name_for
from fusionpbx_api.auth import Principal
from fusionpbx_api.cache import Cache
from fusionpbx_api.crud import present_row
from fusionpbx_api.db import acquire, row_to_dict
from fusionpbx_api.dialplan_xml import (
    APP_UUIDS,
    is_truthy,
    join_action,
    split_action,
    xml_from_details,
)
from fusionpbx_api.errors import ApiError
from fusionpbx_api.query import QuerySpec
from fusionpbx_api.schema import Table

TIME_CONDITION_APP = APP_UUIDS["time_conditions"]
HOUR_TYPES = (
    "year",
    "mon",
    "mday",
    "wday",
    "yday",
    "week",
    "mweek",
    "hour",
    "minute",
    "minute-of-day",
    "time-of-day",
    "date-time",
)

DIALPLAN_COLUMNS = {
    "domain_uuid": "uuid",
    "dialplan_uuid": "uuid",
    "app_uuid": "uuid",
    "hostname": "text",
    "dialplan_context": "text",
    "dialplan_name": "text",
    "dialplan_number": "text",
    "dialplan_destination": "boolean",
    "dialplan_continue": "boolean",
    "dialplan_xml": "text",
    "dialplan_order": "numeric",
    "dialplan_enabled": "boolean",
    "dialplan_description": "text",
    "insert_date": "timestamp with time zone",
    "insert_user": "uuid",
    "update_date": "timestamp with time zone",
    "update_user": "uuid",
}


def time_condition_table() -> Table:
    return Table("time_conditions", "v_dialplans", "dialplan_uuid", DIALPLAN_COLUMNS, True)


def _pick(raw: dict[str, Any], *names: str) -> Any:
    for name in names:
        if name in raw and raw[name] not in (None, ""):
            return raw[name]
    return None


def _minute_of_day(value: str, start: bool) -> str:
    parts = value.split(":")
    minutes = int(parts[0]) * 60 + int(parts[1] if len(parts) > 1 else 0)
    if start:
        minutes += 1
    return str(minutes)


def _condition_data(kind: str, start: Any, stop: Any) -> tuple[str, str]:
    start_text = "" if start is None else str(start)
    stop_text = "" if stop is None else str(stop)
    if kind in {"time-of-day", "time_of_day"}:
        kind = "minute-of-day"
        start_text = _minute_of_day(start_text, True) if start_text else ""
        stop_text = _minute_of_day(stop_text, False) if stop_text else ""
    if start_text and stop_text:
        joiner = "~" if kind == "date-time" else "-"
        return kind, f"{start_text}{joiner}{stop_text}"
    return kind, start_text


def _hours_groups(raw: dict[str, Any]) -> list[dict[str, Any]]:
    hours = raw.get("hours")
    if hours in (None, ""):
        hours = raw.get("time_condition_hours")
    if hours in (None, ""):
        return []
    if isinstance(hours, dict):
        hours = [hours]
    if not isinstance(hours, list):
        raise ApiError(400, "hours must be an object or a list")
    groups = []
    for index, item in enumerate(hours):
        if not isinstance(item, dict):
            raise ApiError(400, "Each hours entry must be an object")
        groups.append(item | {"_index": index})
    return groups


def _group_conditions(group: dict[str, Any]) -> list[tuple[str, str]]:
    conditions: list[tuple[str, str]] = []
    nested = group.get("conditions")
    if isinstance(nested, list):
        for item in nested:
            if not isinstance(item, dict):
                continue
            kind = str(item.get("type") or item.get("variable") or "")
            if not kind:
                continue
            conditions.append(_condition_data(kind, item.get("start"), item.get("stop") or item.get("end")))
        return conditions
    aliases = {
        "time_of_day": "time-of-day",
        "time-of-day": "time-of-day",
        "date_time": "date-time",
        "date-time": "date-time",
        "day_of_week": "wday",
        "wday": "wday",
        "hour": "hour",
        "mon": "mon",
        "mday": "mday",
        "year": "year",
        "week": "week",
        "mweek": "mweek",
    }
    for key, kind in aliases.items():
        if key not in group or group[key] in (None, ""):
            continue
        value = group[key]
        if isinstance(value, dict):
            conditions.append(_condition_data(kind, value.get("start"), value.get("stop") or value.get("end")))
        else:
            text = str(value)
            if kind in {"time-of-day", "date-time"} and ("-" in text or "~" in text):
                sep = "~" if kind == "date-time" or "~" in text else "-"
                start, _, stop = text.partition(sep)
                conditions.append(_condition_data(kind, start, stop))
            elif kind == "wday" and "-" in text:
                start, _, stop = text.partition("-")
                conditions.append(_condition_data(kind, start, stop))
            else:
                conditions.append(_condition_data(kind, text, None))
    if group.get("start") or group.get("stop"):
        conditions.append(_condition_data("time-of-day", group.get("start"), group.get("stop")))
    return conditions


def _detail(
    domain_uuid: str | None,
    dialplan_uuid: str,
    tag: str,
    kind: str,
    data: str,
    group: int,
    order: int,
    break_value: str | None = None,
) -> dict[str, Any]:
    return {
        "domain_uuid": domain_uuid,
        "dialplan_uuid": dialplan_uuid,
        "dialplan_detail_uuid": str(uuid.uuid4()),
        "dialplan_detail_tag": tag,
        "dialplan_detail_type": kind,
        "dialplan_detail_data": data,
        "dialplan_detail_break": break_value,
        "dialplan_detail_inline": None,
        "dialplan_detail_group": group,
        "dialplan_detail_order": order,
        "dialplan_detail_enabled": True,
    }


def build_details(
    domain_uuid: str | None,
    dialplan_uuid: str,
    number: str,
    hours: list[dict[str, Any]],
    match_action: str,
    otherwise_action: str,
) -> list[dict[str, Any]]:
    details: list[dict[str, Any]] = []
    expression = f"^{number}$"
    for group in hours:
        conditions = _group_conditions(group)
        if not conditions:
            continue
        group_id = int(group.get("group") or (500 + int(group.get("_index") or 0) * 5))
        order = 0
        order += 10
        details.append(_detail(domain_uuid, dialplan_uuid, "condition", "destination_number", expression, group_id, order))
        for kind, data in conditions:
            order += 10
            details.append(
                _detail(domain_uuid, dialplan_uuid, "condition", kind, data, group_id, order, "never")
            )
        action = group.get("destination") or group.get("action") or match_action
        app, data = split_action(action)
        if app:
            order += 10
            details.append(_detail(domain_uuid, dialplan_uuid, "action", app, data, group_id, order))
    otherwise_app, otherwise_data = split_action(otherwise_action)
    if otherwise_app:
        details.append(_detail(domain_uuid, dialplan_uuid, "condition", "destination_number", expression, 999, 10))
        details.append(_detail(domain_uuid, dialplan_uuid, "action", otherwise_app, otherwise_data, 999, 20))
    return details


def reconstruct(details: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[int, dict[str, Any]] = {}
    otherwise = ""
    for row in sorted(
        details,
        key=lambda item: (int(item.get("dialplan_detail_group") or 0), int(item.get("dialplan_detail_order") or 0)),
    ):
        group_id = int(row.get("dialplan_detail_group") or 0)
        tag = str(row.get("dialplan_detail_tag") or "")
        kind = str(row.get("dialplan_detail_type") or "")
        data = "" if row.get("dialplan_detail_data") is None else str(row.get("dialplan_detail_data"))
        if tag == "action" and group_id == 999:
            otherwise = join_action(kind, data)
            continue
        if tag == "action":
            groups.setdefault(group_id, {"group": group_id, "conditions": []})
            groups[group_id]["destination"] = join_action(kind, data)
        elif tag == "condition" and kind in HOUR_TYPES:
            groups.setdefault(group_id, {"group": group_id, "conditions": []})
            display_kind = kind
            display_data = data
            if kind == "minute-of-day":
                display_kind = "time-of-day"
                start, _, stop = data.partition("-")
                if start.isdigit():
                    start_min = int(start) - 1
                    start = f"{start_min // 60:02d}:{start_min % 60:02d}"
                if stop.isdigit():
                    stop_min = int(stop)
                    stop = f"{stop_min // 60:02d}:{stop_min % 60:02d}"
                display_data = start if not stop else f"{start}-{stop}"
            groups[group_id]["conditions"].append({"type": display_kind, "value": display_data})
    hours = [groups[key] for key in sorted(groups) if key != 999]
    match = hours[0].get("destination") if hours else ""
    return {
        "hours": hours,
        "time_condition_action": match or "",
        "time_condition_anti_action": otherwise,
    }


async def _details_for(conn: asyncpg.Connection, dialplan_uuid: str) -> list[dict[str, Any]]:
    rows = await conn.fetch(
        """
        select * from v_dialplan_details
        where dialplan_uuid = $1
        order by dialplan_detail_group, dialplan_detail_order
        """,
        dialplan_uuid,
    )
    return [present_row("dialplan_details", row_to_dict(row)) for row in rows]


def present_time_condition(row: dict[str, Any], details: list[dict[str, Any]]) -> dict[str, Any]:
    out = present_row("time_conditions", row)
    out["time_condition_uuid"] = out.get("dialplan_uuid")
    out["time_condition_name"] = out.get("dialplan_name")
    out["time_condition_extension"] = out.get("dialplan_number")
    out["time_condition_enabled"] = out.get("dialplan_enabled")
    out["dialplan_details"] = details
    out.update(reconstruct(details))
    return out


async def list_time_conditions(spec: QuerySpec, principal: Principal) -> list[dict[str, Any]]:
    clauses = ["app_uuid = $1"]
    args: list[Any] = [TIME_CONDITION_APP]
    if not spec.all_domains:
        args.append(spec.domain_uuid)
        if principal.can("time_condition_all") or principal.can("dialplan_global"):
            clauses.append(f"(domain_uuid = ${len(args)} or domain_uuid is null)")
        else:
            clauses.append(f"domain_uuid = ${len(args)}")
    for column, value in spec.filters.items():
        if column in DIALPLAN_COLUMNS:
            args.append(value)
            clauses.append(f"{column} = ${len(args)}")
    sql = f"select * from v_dialplans where {' and '.join(clauses)} order by dialplan_order, dialplan_name"
    if spec.limit is not None:
        sql += f" limit {int(spec.limit)}"
    if spec.offset is not None:
        sql += f" offset {int(spec.offset)}"
    async with acquire() as conn:
        rows = []
        for item in await conn.fetch(sql, *args):
            data = row_to_dict(item)
            details = await _details_for(conn, str(data["dialplan_uuid"]))
            rows.append(present_time_condition(data, details))
    return rows


async def get_time_condition(item_uuid: str, principal: Principal, domain_uuid: str | None) -> dict[str, Any]:
    if domain_uuid and domain_uuid != principal.domain_uuid and not can_foreign_domain(principal) and not can_all_domains(principal, "time_conditions"):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    async with acquire() as conn:
        row = await conn.fetchrow(
            "select * from v_dialplans where dialplan_uuid = $1 and app_uuid = $2",
            item_uuid,
            TIME_CONDITION_APP,
        )
        if row is None:
            raise ApiError(404, "Not found")
        data = row_to_dict(row)
        row_domain = str(data["domain_uuid"]) if data.get("domain_uuid") else None
        if not row_visible(principal, "time_conditions", row_domain, domain_uuid):
            raise ApiError(404, "Not found")
        details = await _details_for(conn, item_uuid)
    return present_time_condition(data, details)


async def save_time_conditions(
    payload: dict[str, Any],
    principal: Principal,
    domain_uuid: str | None,
) -> dict[str, Any]:
    rows = payload.get("time_conditions")
    if not isinstance(rows, list):
        raise ApiError(400, "time_conditions array required")
    saved = []
    async with acquire() as conn:
        async with conn.transaction():
            for raw in rows:
                if not isinstance(raw, dict):
                    raise ApiError(400, "Each row must be an object")
                saved.append(await _save_one(conn, raw, principal, domain_uuid))
    return {"time_conditions": saved}


async def _save_one(
    conn: asyncpg.Connection,
    raw: dict[str, Any],
    principal: Principal,
    domain_uuid: str | None,
) -> dict[str, Any]:
    write_dialplan = is_truthy(raw.get("write_dialplan"))
    dialplan_uuid = str(_pick(raw, "time_condition_uuid", "dialplan_uuid") or uuid.uuid4())
    existing = await conn.fetchrow("select * from v_dialplans where dialplan_uuid = $1", dialplan_uuid)
    exists = existing is not None
    if exists:
        current = row_to_dict(existing)
        if str(current.get("app_uuid") or "") != TIME_CONDITION_APP:
            raise ApiError(404, "Not found")
        current_domain = str(current["domain_uuid"]) if current.get("domain_uuid") else None
        if not row_visible(principal, "time_conditions", current_domain, None):
            raise ApiError(404, "Not found")
        target_domain = current_domain
    else:
        requested = str(_pick(raw, "domain_uuid") or domain_uuid or principal.domain_uuid)
        target_domain = writable_domain(principal, requested)
    principal.require("time_condition_edit" if exists else "time_condition_add")
    domain_name = await domain_name_for(conn, target_domain)
    name = _pick(raw, "time_condition_name", "dialplan_name", "name")
    number = _pick(raw, "time_condition_extension", "dialplan_number", "extension")
    enabled = raw.get("time_condition_enabled", raw.get("dialplan_enabled", raw.get("enabled")))
    context = _pick(raw, "dialplan_context", "time_condition_context") or (None if exists else domain_name)
    order = _pick(raw, "dialplan_order", "time_condition_order")
    description = raw.get("dialplan_description", raw.get("time_condition_description", raw.get("description")))
    if exists:
        current = row_to_dict(existing)
        name = name or current.get("dialplan_name")
        number = number or current.get("dialplan_number")
        if enabled is None:
            enabled = current.get("dialplan_enabled")
        context = context or current.get("dialplan_context") or domain_name
        order = order if order not in (None, "") else current.get("dialplan_order")
        if description is None:
            description = current.get("dialplan_description")
    if not name:
        raise ApiError(400, "time_condition_name required")
    if not number:
        raise ApiError(400, "time_condition_extension required")
    enabled_value = True if enabled is None else is_truthy(enabled)
    order_value = 333 if order in (None, "") else order
    xml = raw.get("dialplan_xml") if not write_dialplan else None
    if exists:
        await conn.execute(
            """
            update v_dialplans
               set dialplan_name = $2,
                   dialplan_number = $3,
                   dialplan_context = $4,
                   dialplan_continue = false,
                   dialplan_order = $5,
                   dialplan_enabled = $6,
                   dialplan_description = $7,
                   app_uuid = $8,
                   dialplan_xml = coalesce($9, dialplan_xml)
             where dialplan_uuid = $1
            """,
            dialplan_uuid,
            str(name).replace("/", ""),
            str(number),
            context,
            order_value,
            enabled_value,
            description,
            TIME_CONDITION_APP,
            xml,
        )
    else:
        await conn.execute(
            """
            insert into v_dialplans (
                dialplan_uuid, domain_uuid, app_uuid, dialplan_name, dialplan_number,
                dialplan_context, dialplan_continue, dialplan_xml, dialplan_order,
                dialplan_enabled, dialplan_description
            ) values ($1,$2,$3,$4,$5,$6,false,$7,$8,$9,$10)
            """,
            dialplan_uuid,
            target_domain,
            TIME_CONDITION_APP,
            str(name).replace("/", ""),
            str(number),
            context or domain_name,
            xml,
            order_value,
            enabled_value,
            description,
        )
    if write_dialplan:
        match_action = _pick(
            raw,
            "time_condition_action",
            "match_destination",
            "destination",
            "dialplan_action",
        )
        otherwise_action = _pick(
            raw,
            "time_condition_anti_action",
            "otherwise_destination",
            "alternate_destination",
            "dialplan_anti_action",
        )
        hours = _hours_groups(raw)
        if exists and not hours:
            current_details = await _details_for(conn, dialplan_uuid)
            rebuilt = reconstruct(current_details)
            hours = rebuilt["hours"]
            match_action = match_action or rebuilt["time_condition_action"]
            otherwise_action = otherwise_action or rebuilt["time_condition_anti_action"]
        if not hours:
            raise ApiError(400, "hours required")
        if not match_action:
            raise ApiError(400, "time_condition_action required")
        if not otherwise_action:
            raise ApiError(400, "time_condition_anti_action required")
        details = build_details(
            target_domain,
            dialplan_uuid,
            str(number),
            hours,
            str(match_action),
            str(otherwise_action),
        )
        await conn.execute("delete from v_dialplan_details where dialplan_uuid = $1", dialplan_uuid)
        for detail in details:
            await conn.execute(
                """
                insert into v_dialplan_details (
                    domain_uuid, dialplan_uuid, dialplan_detail_uuid, dialplan_detail_tag,
                    dialplan_detail_type, dialplan_detail_data, dialplan_detail_break,
                    dialplan_detail_inline, dialplan_detail_group, dialplan_detail_order,
                    dialplan_detail_enabled
                ) values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
                """,
                detail["domain_uuid"],
                detail["dialplan_uuid"],
                detail["dialplan_detail_uuid"],
                detail["dialplan_detail_tag"],
                detail["dialplan_detail_type"],
                detail["dialplan_detail_data"],
                detail["dialplan_detail_break"],
                detail["dialplan_detail_inline"],
                detail["dialplan_detail_group"],
                detail["dialplan_detail_order"],
                detail["dialplan_detail_enabled"],
            )
        stored = row_to_dict(await conn.fetchrow("select * from v_dialplans where dialplan_uuid = $1", dialplan_uuid))
        xml_text = xml_from_details(stored, details)
        await conn.execute("update v_dialplans set dialplan_xml = $2 where dialplan_uuid = $1", dialplan_uuid, xml_text)
    stored = row_to_dict(await conn.fetchrow("select * from v_dialplans where dialplan_uuid = $1", dialplan_uuid))
    details = await _details_for(conn, dialplan_uuid)
    Cache().invalidate_write("time_conditions", stored)
    Cache().invalidate_write("dialplans", stored)
    return present_time_condition(stored, details)


async def delete_time_condition(item_uuid: str, principal: Principal, domain_uuid: str | None) -> None:
    principal.require("time_condition_delete")
    if domain_uuid and domain_uuid != principal.domain_uuid and not can_foreign_domain(principal):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    async with acquire() as conn:
        row = await conn.fetchrow(
            "select * from v_dialplans where dialplan_uuid = $1 and app_uuid = $2",
            item_uuid,
            TIME_CONDITION_APP,
        )
        if row is None:
            raise ApiError(404, "Not found")
        data = row_to_dict(row)
        row_domain = str(data["domain_uuid"]) if data.get("domain_uuid") else None
        if not row_visible(principal, "time_conditions", row_domain, domain_uuid):
            raise ApiError(404, "Not found")
        await delete_linked_dialplan(conn, item_uuid, data.get("domain_uuid"))
        Cache().invalidate_write("time_conditions", data)
        Cache().invalidate_write("dialplans", data)
