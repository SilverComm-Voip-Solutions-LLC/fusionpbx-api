import uuid
from typing import Any

import asyncpg

from fusionpbx_api.access import (
    can_all_domains,
    can_foreign_domain,
    cdr_limited,
    redact_row,
    row_visible,
    writable_domain,
)
from fusionpbx_api.app_dialplans import delete_linked_dialplan, sync_app_dialplan
from fusionpbx_api.auth import Principal
from fusionpbx_api.cache import Cache
from fusionpbx_api.db import acquire, row_to_dict
from fusionpbx_api.dialplan_xml import WRITE_DIALPLAN_RESOURCES, is_truthy
from fusionpbx_api.errors import ApiError
from fusionpbx_api.query import QuerySpec
from fusionpbx_api.schema import (
    ALIASES,
    GLOBAL_TABLES,
    OUTPUT_ALIASES,
    RELATIONS,
    UNSCOPED_TABLES,
    Table,
    table_name,
)

PARENT_LINKS: dict[str, tuple[str, str]] = {
    "device_lines": ("devices", "device_uuid"),
    "device_keys": ("devices", "device_uuid"),
    "device_settings": ("devices", "device_uuid"),
    "extension_users": ("extensions", "extension_uuid"),
    "dialplan_details": ("dialplans", "dialplan_uuid"),
    "ivr_menu_options": ("ivr_menus", "ivr_menu_uuid"),
    "ring_group_destinations": ("ring_groups", "ring_group_uuid"),
    "ring_group_users": ("ring_groups", "ring_group_uuid"),
    "call_center_tiers": ("call_center_queues", "call_center_queue_uuid"),
    "api_event_headers": ("api_events", "api_event_uuid"),
    "user_settings": ("users", "user_uuid"),
    "user_groups": ("users", "user_uuid"),
    "conference_rooms": ("conference_centers", "conference_center_uuid"),
}

DEFAULT_GROUP_LEVELS = {"superadmin": 80, "admin": 50, "user": 10}

_tables: dict[str, Table] = {}


async def load_table(resource: str) -> Table:
    if resource in _tables:
        return _tables[resource]
    name = table_name(resource)
    async with acquire() as conn:
        rows = await conn.fetch(
            """
            select column_name, data_type
            from information_schema.columns
            where table_schema = 'public' and table_name = $1
            order by ordinal_position
            """,
            name,
        )
        if not rows:
            raise ApiError(404, f"Unknown resource {resource}")
        pk_row = await conn.fetchrow(
            """
            select kcu.column_name
            from information_schema.table_constraints tc
            join information_schema.key_column_usage kcu
              on tc.constraint_name = kcu.constraint_name
             and tc.table_schema = kcu.table_schema
            where tc.table_schema = 'public'
              and tc.table_name = $1
              and tc.constraint_type = 'PRIMARY KEY'
            """,
            name,
        )
    columns = {row["column_name"]: row["data_type"] for row in rows}
    primary_key = pk_row["column_name"] if pk_row else next(iter(columns))
    scoped = "domain_uuid" in columns and resource not in UNSCOPED_TABLES
    table = Table(resource, name, primary_key, columns, scoped)
    _tables[resource] = table
    return table


def coerce(value: Any, data_type: str) -> Any:
    if value is None or value == "":
        return None
    if data_type.startswith("timestamp"):
        from datetime import datetime, timezone

        if str(value).strip().lower() == "now()":
            return datetime.now(timezone.utc)
        if isinstance(value, datetime):
            return value
        return datetime.fromisoformat(str(value).replace(" ", "T", 1))
    if data_type == "boolean":
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in {"true", "t", "1", "yes"}:
            return True
        if text in {"false", "f", "0", "no"}:
            return False
        raise ApiError(400, f"Invalid boolean {value}")
    if data_type in {"integer", "bigint", "smallint"}:
        return int(value)
    if data_type in {"numeric", "double precision", "real"}:
        return float(value)
    return value


def present_row(resource: str, row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in row.items():
        if isinstance(value, bool):
            out[key] = "true" if value else "false"
        else:
            out[key] = value
    for source, alias in OUTPUT_ALIASES.get(resource, {}).items():
        if source in out and alias not in out:
            out[alias] = out[source]
    return out


def normalize_row(resource: str, row: dict[str, Any], table: Table) -> dict[str, Any]:
    aliases = ALIASES.get(resource, {})
    out: dict[str, Any] = {}
    for key, value in row.items():
        column = aliases.get(key, key)
        if column in table.columns:
            out[column] = coerce(value, table.columns[column])
    return out


def _cdr_clause(resource: str, principal: Principal, args: list[Any]) -> str | None:
    if resource not in {"xml_cdr", "view_call_recordings"} or not cdr_limited(principal):
        return None
    if not principal.extension_uuids:
        return "false"
    args.append(list(principal.extension_uuids))
    placeholder = f"${len(args)}"
    if resource == "xml_cdr":
        return f"extension_uuid = any({placeholder}::uuid[])"
    return (
        "xml_cdr_uuid in (select xml_cdr_uuid from v_xml_cdr "
        f"where extension_uuid = any({placeholder}::uuid[]))"
    )


def _finish(resource: str, row: dict[str, Any], principal: Principal) -> dict[str, Any]:
    return redact_row(resource, present_row(resource, row), principal)


async def list_rows(table: Table, spec: QuerySpec, principal: Principal) -> list[dict[str, Any]]:
    fields = spec.fields or list(table.columns)
    select = ", ".join(fields)
    clauses = ["true"]
    args: list[Any] = []
    if table.has_domain and not spec.all_domains:
        args.append(spec.domain_uuid)
        global_permission = GLOBAL_TABLES.get(table.resource)
        if global_permission and principal.can(global_permission):
            clauses.append(f"(domain_uuid = ${len(args)} or domain_uuid is null)")
        else:
            clauses.append(f"domain_uuid = ${len(args)}")
    cdr = _cdr_clause(table.resource, principal, args)
    if cdr:
        clauses.append(cdr)
    for column, value in spec.filters.items():
        args.append(coerce(value, table.columns[column]))
        clauses.append(f"{column} = ${len(args)}")
    for column, (start, end) in spec.ranges.items():
        args.append(coerce(start, table.columns[column]))
        clauses.append(f"{column} >= ${len(args)}")
        args.append(coerce(end, table.columns[column]))
        clauses.append(f"{column} <= ${len(args)}")
    sql = f"select {select} from {table.name} where {' and '.join(clauses)}"
    if spec.order_by:
        sql += f" order by {spec.order_by}"
    if spec.limit is not None:
        sql += f" limit {int(spec.limit)}"
    if spec.offset is not None:
        sql += f" offset {int(spec.offset)}"
    async with acquire() as conn:
        rows = [_finish(table.resource, row_to_dict(row), principal) for row in await conn.fetch(sql, *args)]
        await attach_relations(conn, table.resource, rows, principal)
    return rows


async def get_row(table: Table, item_uuid: str, principal: Principal, domain_uuid: str | None) -> dict[str, Any]:
    if domain_uuid and domain_uuid != principal.domain_uuid and not can_foreign_domain(principal) and not can_all_domains(principal, table.resource):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    async with acquire() as conn:
        row = await conn.fetchrow(f"select * from {table.name} where {table.primary_key} = $1", item_uuid)
        if row is None:
            raise ApiError(404, "Not found")
        data = row_to_dict(row)
        if table.has_domain and not row_visible(principal, table.resource, _domain(data), domain_uuid):
            raise ApiError(404, "Not found")
        if not await _cdr_visible(conn, table.resource, data, principal):
            raise ApiError(404, "Not found")
        finished = _finish(table.resource, data, principal)
        await attach_relations(conn, table.resource, [finished], principal)
    return finished


def _domain(row: dict[str, Any]) -> str | None:
    value = row.get("domain_uuid")
    return str(value) if value else None


async def _cdr_visible(
    conn: asyncpg.Connection,
    resource: str,
    row: dict[str, Any],
    principal: Principal,
) -> bool:
    if resource not in {"xml_cdr", "view_call_recordings"} or not cdr_limited(principal):
        return True
    extension_uuid = row.get("extension_uuid")
    if resource == "view_call_recordings" and row.get("xml_cdr_uuid"):
        extension_uuid = await conn.fetchval(
            "select extension_uuid from v_xml_cdr where xml_cdr_uuid = $1",
            row["xml_cdr_uuid"],
        )
    return bool(extension_uuid) and str(extension_uuid) in principal.extension_uuids


async def attach_relations(
    conn: asyncpg.Connection,
    resource: str,
    rows: list[dict[str, Any]],
    principal: Principal,
) -> None:
    for child, fk in RELATIONS.get(resource, []):
        try:
            child_table = await load_table(child)
        except ApiError:
            continue
        ids = [row.get(fk) for row in rows if row.get(fk)]
        if not ids:
            for row in rows:
                row[child] = []
            continue
        cast = "uuid" if child_table.columns.get(fk) == "uuid" else "text"
        fetched = await conn.fetch(
            f"select * from {child_table.name} where {fk} = any($1::{cast}[])",
            ids,
        )
        grouped: dict[str, list[dict[str, Any]]] = {}
        parents = {str(row.get(fk)): row for row in rows}
        for item in fetched:
            data = row_to_dict(item)
            parent = parents.get(str(data.get(fk)))
            if parent is None:
                continue
            if child_table.has_domain and not _same_domain(parent.get("domain_uuid"), data.get("domain_uuid")):
                continue
            if child == "view_call_recordings":
                continue
            grouped.setdefault(str(data.get(fk)), []).append(_finish(child, data, principal))
        for row in rows:
            row[child] = grouped.get(str(row.get(fk)), [])


def _same_domain(parent_domain: Any, child_domain: Any) -> bool:
    if parent_domain in (None, "") and child_domain in (None, ""):
        return True
    return str(parent_domain or "") == str(child_domain or "")


async def upsert_payload(
    payload: dict[str, Any],
    principal: Principal,
    domain_uuid: str | None,
    conn: asyncpg.Connection | None = None,
) -> dict[str, Any]:
    if conn is None:
        async with acquire() as owned:
            async with owned.transaction():
                return await upsert_payload(payload, principal, domain_uuid, owned)
    written: dict[str, Any] = {}
    cache = Cache()
    for resource, rows in payload.items():
        if not isinstance(rows, list):
            continue
        table = await load_table(resource)
        saved = []
        for raw in rows:
            if not isinstance(raw, dict):
                raise ApiError(400, "Each row must be an object")
            nested = {key: value for key, value in raw.items() if isinstance(value, list)}
            write_dialplan = is_truthy(raw.get("write_dialplan"))
            row = normalize_row(resource, raw, table)
            pk = row.get(table.primary_key) or str(uuid.uuid4())
            row[table.primary_key] = pk
            existing = await conn.fetchrow(
                f"select * from {table.name} where {table.primary_key} = $1",
                pk,
            )
            exists = existing is not None
            if not exists and resource == "devices":
                mac_column = "device_address" if "device_address" in table.columns else "device_mac_address"
                mac = row.get(mac_column)
                target_domain = writable_domain(principal, str(row.get("domain_uuid") or domain_uuid or "") or None)
                if mac and table.has_domain:
                    existing_pk = await conn.fetchval(
                        f"select {table.primary_key} from {table.name} where domain_uuid = $1 and {mac_column} = $2",
                        target_domain,
                        mac,
                    )
                    if existing_pk:
                        pk = str(existing_pk)
                        row[table.primary_key] = pk
                        existing = await conn.fetchrow(
                            f"select * from {table.name} where {table.primary_key} = $1",
                            pk,
                        )
                        exists = existing is not None
            if exists:
                current = row_to_dict(existing)
                current_domain = _domain(current)
                if table.has_domain and not row_visible(principal, resource, current_domain, None):
                    if not (current_domain and current_domain != principal.domain_uuid and can_foreign_domain(principal)):
                        raise ApiError(404, "Not found")
                if current_domain is None and GLOBAL_TABLES.get(resource) and not principal.can(GLOBAL_TABLES[resource]):
                    raise ApiError(403, f"Forbidden, does not have the '{GLOBAL_TABLES[resource]}' permission.")
                if table.has_domain:
                    row["domain_uuid"] = current.get("domain_uuid")
            elif table.has_domain:
                requested = str(row.get("domain_uuid") or domain_uuid or principal.domain_uuid)
                row["domain_uuid"] = writable_domain(principal, requested)
            elif resource in GLOBAL_TABLES and not row.get("domain_uuid"):
                if not principal.can(GLOBAL_TABLES[resource]) and "domain_uuid" in row:
                    raise ApiError(403, f"Forbidden, does not have the '{GLOBAL_TABLES[resource]}' permission.")
            action = "edit" if exists else "add"
            principal.require(f"{_stem(resource)}_{action}")
            await _authorize_write(conn, resource, row, principal, exists)
            await _require_parent(conn, resource, row, principal)
            if exists:
                assignments = []
                args: list[Any] = []
                for column, value in row.items():
                    if column == table.primary_key or column == "domain_uuid":
                        continue
                    args.append(value)
                    assignments.append(f"{column} = ${len(args)}")
                args.append(pk)
                if assignments:
                    await conn.execute(
                        f"update {table.name} set {', '.join(assignments)} where {table.primary_key} = ${len(args)}",
                        *args,
                    )
            else:
                columns = list(row)
                placeholders = ", ".join(f"${i}" for i in range(1, len(columns) + 1))
                await conn.execute(
                    f"insert into {table.name} ({', '.join(columns)}) values ({placeholders})",
                    *[row[column] for column in columns],
                )
            stored = _finish(
                resource,
                row_to_dict(await conn.fetchrow(f"select * from {table.name} where {table.primary_key} = $1", pk)),
                principal,
            )
            saved.append(stored)
            cache.invalidate_write(resource, stored)
            relation_fks = dict(RELATIONS.get(resource, []))
            for child, child_rows in nested.items():
                if not isinstance(child_rows, list):
                    continue
                fk = relation_fks.get(child)
                filled = []
                for child_row in child_rows:
                    if not isinstance(child_row, dict):
                        continue
                    item = dict(child_row)
                    if fk and not item.get(fk):
                        item[fk] = stored.get(fk) or stored.get(table.primary_key)
                    if stored.get("domain_uuid"):
                        item["domain_uuid"] = stored.get("domain_uuid")
                    filled.append(item)
                if filled:
                    nested_written = await upsert_payload(
                        {child: filled},
                        principal,
                        stored.get("domain_uuid"),
                        conn,
                    )
                    stored[child] = nested_written.get(child, [])
            if write_dialplan:
                if resource in WRITE_DIALPLAN_RESOURCES:
                    synced = await sync_app_dialplan(conn, resource, stored)
                    refreshed = await conn.fetchrow(
                        f"select * from {table.name} where {table.primary_key} = $1",
                        stored[table.primary_key],
                    )
                    if refreshed is not None:
                        nested_children = {
                            key: stored[key] for key in stored if isinstance(stored.get(key), list)
                        }
                        stored = _finish(resource, row_to_dict(refreshed), principal)
                        stored.update(nested_children)
                    stored["dialplan_uuid"] = synced.get("dialplan_uuid") or stored.get("dialplan_uuid")
                    cache.invalidate_write(resource, stored)
                    saved[-1] = stored
        written[resource] = saved
    return written


async def _authorize_write(
    conn: asyncpg.Connection,
    resource: str,
    row: dict[str, Any],
    principal: Principal,
    exists: bool,
) -> None:
    if resource == "users":
        if "api_key" in row and row.get("api_key") and not principal.can("api_key"):
            raise ApiError(403, "Forbidden, does not have the 'api_key' permission.")
        if exists:
            await _reject_foreign_superadmin(conn, str(row.get("user_uuid")), principal)
    if resource == "user_groups":
        group_name = str(row.get("group_name") or "")
        if not group_name and exists:
            return
        await _require_assignable_group(conn, principal, group_name)
        if row.get("user_uuid"):
            await _reject_foreign_superadmin(conn, str(row["user_uuid"]), principal)


async def _reject_foreign_superadmin(conn: asyncpg.Connection, user_uuid: str, principal: Principal) -> None:
    if "superadmin" in principal.groups or not user_uuid:
        return
    found = await conn.fetchval(
        "select 1 from v_user_groups where user_uuid = $1 and group_name = 'superadmin'",
        user_uuid,
    )
    if found:
        raise ApiError(403, "Forbidden, only a superadmin can change a superadmin account.")


async def _require_assignable_group(conn: asyncpg.Connection, principal: Principal, group_name: str) -> None:
    if not group_name:
        raise ApiError(400, "group_name required")
    if group_name == "superadmin" and "superadmin" not in principal.groups:
        raise ApiError(403, "Forbidden, only a superadmin can assign the superadmin group.")
    if "superadmin" in principal.groups:
        return
    level = await conn.fetchval(
        "select group_level from v_groups where group_name = $1 order by group_level desc nulls last limit 1",
        group_name,
    )
    group_level = int(level) if level is not None else DEFAULT_GROUP_LEVELS.get(group_name, 0)
    if group_level > principal.group_level:
        raise ApiError(403, "Forbidden, group level is higher than the caller.")


async def _require_parent(
    conn: asyncpg.Connection,
    resource: str,
    row: dict[str, Any],
    principal: Principal,
) -> None:
    link = PARENT_LINKS.get(resource)
    if link is None:
        if resource == "call_center_tiers" and row.get("queue_name") and row.get("domain_uuid"):
            found = await conn.fetchval(
                "select 1 from v_call_center_queues where queue_name = $1 and domain_uuid = $2",
                row["queue_name"],
                row["domain_uuid"],
            )
            if not found:
                raise ApiError(404, "Not found")
        return
    parent_resource, fk = link
    parent_id = row.get(fk)
    if not parent_id:
        return
    parent = await load_table(parent_resource)
    parent_row = await conn.fetchrow(
        f"select * from {parent.name} where {parent.primary_key} = $1",
        parent_id,
    )
    if parent_row is None:
        raise ApiError(404, "Not found")
    parent_data = row_to_dict(parent_row)
    parent_domain = _domain(parent_data)
    if parent.has_domain and not row_visible(principal, parent_resource, parent_domain, None):
        if not (parent_domain and can_foreign_domain(principal)):
            raise ApiError(404, "Not found")
    if row.get("domain_uuid") and parent_domain and str(row["domain_uuid"]) != parent_domain:
        raise ApiError(403, "Forbidden, parent row belongs to another domain.")


def _stem(resource: str) -> str:
    from fusionpbx_api.schema import permission_stem

    return permission_stem(resource)


async def delete_row(table: Table, item_uuid: str, principal: Principal, domain_uuid: str | None) -> None:
    principal.require(f"{_stem(table.resource)}_delete")
    if domain_uuid and domain_uuid != principal.domain_uuid and not can_foreign_domain(principal):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    async with acquire() as conn:
        row = await conn.fetchrow(f"select * from {table.name} where {table.primary_key} = $1", item_uuid)
        if row is None:
            raise ApiError(404, "Not found")
        data = row_to_dict(row)
        if table.has_domain and not row_visible(principal, table.resource, _domain(data), domain_uuid):
            if not (_domain(data) and _domain(data) != principal.domain_uuid and can_foreign_domain(principal) and (domain_uuid is None or domain_uuid == _domain(data))):
                raise ApiError(404, "Not found")
        if _domain(data) is None and GLOBAL_TABLES.get(table.resource) and not principal.can(GLOBAL_TABLES[table.resource]):
            raise ApiError(403, f"Forbidden, does not have the '{GLOBAL_TABLES[table.resource]}' permission.")
        if table.resource == "users":
            await _reject_foreign_superadmin(conn, item_uuid, principal)
        if table.resource in {
            "destinations",
            "ivr_menus",
            "ring_groups",
            "call_flows",
            "call_center_queues",
            "conferences",
            "conference_centers",
            "fax",
            "fifo",
        } and data.get("dialplan_uuid"):
            await delete_linked_dialplan(conn, data["dialplan_uuid"], data.get("domain_uuid"))
        if table.resource == "dialplans":
            await conn.execute(
                "delete from v_dialplan_details where dialplan_uuid = $1 and domain_uuid is not distinct from $2",
                item_uuid,
                data.get("domain_uuid"),
            )
        if table.resource == "ivr_menus":
            await conn.execute(
                "delete from v_ivr_menu_options where ivr_menu_uuid = $1 and domain_uuid is not distinct from $2",
                item_uuid,
                data.get("domain_uuid"),
            )
        if table.resource == "ring_groups":
            await conn.execute(
                "delete from v_ring_group_destinations where ring_group_uuid = $1 and domain_uuid is not distinct from $2",
                item_uuid,
                data.get("domain_uuid"),
            )
            await conn.execute(
                "delete from v_ring_group_users where ring_group_uuid = $1 and domain_uuid is not distinct from $2",
                item_uuid,
                data.get("domain_uuid"),
            )
        if table.resource == "api_events":
            await conn.execute(
                "delete from v_api_event_headers where api_event_uuid = $1 and domain_uuid is not distinct from $2",
                item_uuid,
                data.get("domain_uuid"),
            )
        await conn.execute(f"delete from {table.name} where {table.primary_key} = $1", item_uuid)
        Cache().invalidate_write(table.resource, data)
        from fusionpbx_api.media import delete_media

        delete_media(table.resource, data)
