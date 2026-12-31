"""Create, update, and delete the dialplans that activate FusionPBX apps."""

from __future__ import annotations

import uuid
from typing import Any

import asyncpg

from fusionpbx_api.cache import Cache
from fusionpbx_api.db import row_to_dict
from fusionpbx_api.dialplan_xml import (
    APP_UUIDS,
    LINKED_DIALPLAN_RESOURCES,
    call_center_xml,
    call_flow_xml,
    conference_center_xml,
    conference_xml,
    destination_xml,
    fax_xml,
    fifo_xml,
    flag_text,
    ivr_menu_xml,
    ring_group_xml,
)
from fusionpbx_api.errors import ApiError


async def domain_name_for(conn: asyncpg.Connection, domain_uuid: str | None) -> str:
    if not domain_uuid:
        return ""
    name = await conn.fetchval("select domain_name from v_domains where domain_uuid = $1", domain_uuid)
    return str(name or "")


async def load_settings(conn: asyncpg.Connection, domain_uuid: str | None) -> dict[str, Any]:
    settings: dict[str, Any] = {}
    try:
        defaults = await conn.fetch(
            """
            select default_setting_category, default_setting_subcategory, default_setting_value
            from v_default_settings
            where default_setting_enabled = true
            """
        )
    except asyncpg.UndefinedTableError:
        defaults = []
    for row in defaults:
        category = str(row["default_setting_category"] or "")
        subcategory = str(row["default_setting_subcategory"] or "")
        settings.setdefault(category, {})[subcategory] = row["default_setting_value"]
    if domain_uuid:
        try:
            domain_rows = await conn.fetch(
                """
                select domain_setting_category, domain_setting_subcategory, domain_setting_value
                from v_domain_settings
                where domain_uuid = $1 and domain_setting_enabled = true
                """,
                domain_uuid,
            )
        except asyncpg.UndefinedTableError:
            domain_rows = []
        for row in domain_rows:
            category = str(row["domain_setting_category"] or "")
            subcategory = str(row["domain_setting_subcategory"] or "")
            settings.setdefault(category, {})[subcategory] = row["domain_setting_value"]
    return settings


async def delete_linked_dialplan(
    conn: asyncpg.Connection,
    dialplan_uuid: Any,
    domain_uuid: Any,
) -> None:
    if not dialplan_uuid:
        return
    await conn.execute(
        "delete from v_dialplan_details where dialplan_uuid = $1 and domain_uuid is not distinct from $2",
        dialplan_uuid,
        domain_uuid,
    )
    await conn.execute(
        "delete from v_dialplans where dialplan_uuid = $1 and domain_uuid is not distinct from $2",
        dialplan_uuid,
        domain_uuid,
    )


async def upsert_dialplan(
    conn: asyncpg.Connection,
    *,
    dialplan_uuid: str,
    domain_uuid: str | None,
    app_uuid: str,
    name: str,
    number: str | None,
    context: str,
    xml: str,
    order: Any,
    enabled: Any,
    description: Any,
    continue_flag: str = "false",
) -> None:
    existing = await conn.fetchrow("select dialplan_uuid from v_dialplans where dialplan_uuid = $1", dialplan_uuid)
    enabled_value = None if enabled is None else bool(flag_text(enabled) == "true")
    if existing:
        await conn.execute(
            """
            update v_dialplans
               set domain_uuid = $2,
                   app_uuid = $3,
                   dialplan_name = $4,
                   dialplan_number = $5,
                   dialplan_context = $6,
                   dialplan_continue = $7,
                   dialplan_xml = $8,
                   dialplan_order = $9,
                   dialplan_enabled = $10,
                   dialplan_description = $11
             where dialplan_uuid = $1
            """,
            dialplan_uuid,
            domain_uuid,
            app_uuid,
            name,
            number,
            context,
            continue_flag == "true",
            xml,
            order,
            enabled_value,
            description,
        )
    else:
        await conn.execute(
            """
            insert into v_dialplans (
                dialplan_uuid, domain_uuid, app_uuid, dialplan_name, dialplan_number,
                dialplan_context, dialplan_continue, dialplan_xml, dialplan_order,
                dialplan_enabled, dialplan_description
            ) values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
            """,
            dialplan_uuid,
            domain_uuid,
            app_uuid,
            name,
            number,
            context,
            continue_flag == "true",
            xml,
            order,
            enabled_value,
            description,
        )
    Cache().invalidate_write(
        "dialplans",
        {"dialplan_context": context, "dialplan_number": number},
    )


def _order(value: Any, default: str) -> Any:
    return default if value in (None, "") else value


async def sync_app_dialplan(conn: asyncpg.Connection, resource: str, row: dict[str, Any]) -> dict[str, Any]:
    if resource == "call_block":
        await _enable_call_block(conn, row.get("domain_uuid"))
        return row
    if resource not in LINKED_DIALPLAN_RESOURCES:
        return row
    table, pk = _table_for(resource)
    stored = await conn.fetchrow(f"select * from {table} where {pk} = $1", row[pk])
    if stored is None:
        raise ApiError(404, "Not found")
    data = row_to_dict(stored)
    domain_uuid = str(data["domain_uuid"]) if data.get("domain_uuid") else None
    domain_name = await domain_name_for(conn, domain_uuid)
    context_fields = {
        "call_flows": "call_flow_context",
        "ivr_menus": "ivr_menu_context",
        "ring_groups": "ring_group_context",
        "call_center_queues": "queue_context",
        "conferences": "conference_context",
    }
    context_field = context_fields.get(resource)
    if context_field and not data.get(context_field) and domain_name:
        await conn.execute(
            f"update {table} set {context_field} = $1 where {pk} = $2",
            domain_name,
            data[pk],
        )
        data[context_field] = domain_name
    settings = await load_settings(conn, domain_uuid)
    dialplan_uuid = str(data.get("dialplan_uuid") or uuid.uuid4())
    spec = _spec(resource, data, dialplan_uuid, domain_name, settings)
    await upsert_dialplan(conn, domain_uuid=domain_uuid, **spec)
    if str(data.get("dialplan_uuid") or "") != dialplan_uuid:
        await conn.execute(
            f"update {table} set dialplan_uuid = $1 where {pk} = $2",
            dialplan_uuid,
            data[pk],
        )
        data["dialplan_uuid"] = dialplan_uuid
    return data


def _table_for(resource: str) -> tuple[str, str]:
    mapping = {
        "destinations": ("v_destinations", "destination_uuid"),
        "ivr_menus": ("v_ivr_menus", "ivr_menu_uuid"),
        "ring_groups": ("v_ring_groups", "ring_group_uuid"),
        "call_flows": ("v_call_flows", "call_flow_uuid"),
        "call_center_queues": ("v_call_center_queues", "call_center_queue_uuid"),
        "conferences": ("v_conferences", "conference_uuid"),
        "conference_centers": ("v_conference_centers", "conference_center_uuid"),
        "fax": ("v_fax", "fax_uuid"),
        "fifo": ("v_fifo", "fifo_uuid"),
    }
    return mapping[resource]


def _spec(
    resource: str,
    row: dict[str, Any],
    dialplan_uuid: str,
    domain_name: str,
    settings: dict[str, Any],
) -> dict[str, Any]:
    if resource == "call_flows":
        context = str(row.get("call_flow_context") or domain_name)
        return {
            "dialplan_uuid": dialplan_uuid,
            "app_uuid": APP_UUIDS["call_flows"],
            "name": str(row.get("call_flow_name") or ""),
            "number": row.get("call_flow_extension"),
            "context": context,
            "xml": call_flow_xml(row, dialplan_uuid),
            "order": "333",
            "enabled": row.get("call_flow_enabled"),
            "description": row.get("call_flow_description"),
        }
    if resource == "ivr_menus":
        return {
            "dialplan_uuid": dialplan_uuid,
            "app_uuid": APP_UUIDS["ivr_menus"],
            "name": str(row.get("ivr_menu_name") or ""),
            "number": row.get("ivr_menu_extension"),
            "context": str(row.get("ivr_menu_context") or domain_name),
            "xml": ivr_menu_xml(row, dialplan_uuid, settings),
            "order": "101",
            "enabled": row.get("ivr_menu_enabled"),
            "description": row.get("ivr_menu_description"),
        }
    if resource == "ring_groups":
        return {
            "dialplan_uuid": dialplan_uuid,
            "app_uuid": APP_UUIDS["ring_groups"],
            "name": str(row.get("ring_group_name") or ""),
            "number": row.get("ring_group_extension"),
            "context": str(row.get("ring_group_context") or domain_name),
            "xml": ring_group_xml(row, dialplan_uuid, settings),
            "order": "101",
            "enabled": row.get("ring_group_enabled"),
            "description": row.get("ring_group_description"),
        }
    if resource == "conferences":
        return {
            "dialplan_uuid": dialplan_uuid,
            "app_uuid": APP_UUIDS["conferences"],
            "name": str(row.get("conference_name") or ""),
            "number": row.get("conference_extension"),
            "context": str(row.get("conference_context") or domain_name),
            "xml": conference_xml(row, dialplan_uuid, domain_name),
            "order": "333",
            "enabled": row.get("conference_enabled"),
            "description": row.get("conference_description"),
        }
    if resource == "conference_centers":
        return {
            "dialplan_uuid": dialplan_uuid,
            "app_uuid": APP_UUIDS["conference_centers"],
            "name": str(row.get("conference_center_name") or ""),
            "number": row.get("conference_center_extension"),
            "context": domain_name,
            "xml": conference_center_xml(row, dialplan_uuid),
            "order": "333",
            "enabled": row.get("conference_center_enabled"),
            "description": row.get("conference_center_description"),
        }
    if resource == "fax":
        return {
            "dialplan_uuid": dialplan_uuid,
            "app_uuid": APP_UUIDS["fax"],
            "name": str(row.get("fax_name") or row.get("fax_extension") or ""),
            "number": row.get("fax_extension"),
            "context": domain_name,
            "xml": fax_xml(row, dialplan_uuid, domain_name),
            "order": "40",
            "enabled": True,
            "description": row.get("fax_description"),
        }
    if resource == "fifo":
        return {
            "dialplan_uuid": dialplan_uuid,
            "app_uuid": APP_UUIDS["fifo"],
            "name": str(row.get("fifo_name") or ""),
            "number": row.get("fifo_extension"),
            "context": domain_name,
            "xml": fifo_xml(row, dialplan_uuid, domain_name),
            "order": _order(row.get("fifo_order"), "333"),
            "enabled": row.get("fifo_enabled"),
            "description": row.get("fifo_description"),
        }
    if resource == "call_center_queues":
        switch = settings.get("switch") if isinstance(settings.get("switch"), dict) else {}
        return {
            "dialplan_uuid": dialplan_uuid,
            "app_uuid": APP_UUIDS["call_center_queues"],
            "name": str(row.get("queue_name") or ""),
            "number": row.get("queue_extension"),
            "context": str(row.get("queue_context") or domain_name),
            "xml": call_center_xml(row, dialplan_uuid, domain_name, str(switch.get("sounds") or "")),
            "order": "230",
            "enabled": True,
            "description": row.get("queue_description"),
        }
    destination_type = str(row.get("destination_type") or "inbound")
    app_uuid = APP_UUIDS["destinations_local"] if destination_type == "local" else APP_UUIDS["destinations_inbound"]
    return {
        "dialplan_uuid": dialplan_uuid,
        "app_uuid": app_uuid,
        "name": str(row.get("destination_description") or row.get("destination_number") or ""),
        "number": row.get("destination_number"),
        "context": str(row.get("destination_context") or "public"),
        "xml": destination_xml(row, dialplan_uuid, domain_name),
        "order": _order(row.get("destination_order"), "100"),
        "enabled": row.get("destination_enabled"),
        "description": row.get("destination_description"),
    }


async def _enable_call_block(conn: asyncpg.Connection, domain_uuid: Any) -> None:
    if not domain_uuid:
        return
    rows = await conn.fetch(
        """
        select dialplan_uuid, dialplan_context
        from v_dialplans
        where domain_uuid = $1
          and app_uuid = $2
          and dialplan_enabled is distinct from true
        """,
        domain_uuid,
        APP_UUIDS["call_block"],
    )
    for row in rows:
        await conn.execute(
            "update v_dialplans set dialplan_enabled = true where dialplan_uuid = $1",
            row["dialplan_uuid"],
        )
        Cache().invalidate_write("dialplans", {"dialplan_context": row["dialplan_context"]})
