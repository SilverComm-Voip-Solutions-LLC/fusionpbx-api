import uuid
from typing import Any

import asyncpg

from fusionpbx_api.auth import Principal
from fusionpbx_api.cache import Cache
from fusionpbx_api.db import acquire, row_to_dict
from fusionpbx_api.errors import ApiError
from fusionpbx_api.query import QuerySpec
from fusionpbx_api.schema import ALIASES, GLOBAL_TABLES, OUTPUT_ALIASES, RELATIONS, UNSCOPED_TABLES, Table, table_name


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
    elif table.has_domain and spec.all_domains and not (
        principal.can("domain_view") or principal.can(f"{_stem(table.resource)}_all")
    ):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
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
        rows = [present_row(table.resource, row_to_dict(row)) for row in await conn.fetch(sql, *args)]
        await attach_relations(conn, table.resource, rows)
    return rows


async def get_row(table: Table, item_uuid: str, principal: Principal, domain_uuid: str | None) -> dict[str, Any]:
    clauses = [f"{table.primary_key} = $1"]
    args: list[Any] = [item_uuid]
    if table.has_domain:
        if domain_uuid:
            if domain_uuid != principal.domain_uuid and not principal.can("domain_view"):
                raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
            args.append(domain_uuid)
            clauses.append(f"domain_uuid = ${len(args)}")
        elif not principal.can("domain_view"):
            args.append(principal.domain_uuid)
            clauses.append(f"domain_uuid = ${len(args)}")
    sql = f"select * from {table.name} where {' and '.join(clauses)}"
    async with acquire() as conn:
        row = await conn.fetchrow(sql, *args)
        if row is None:
            raise ApiError(404, "Not found")
        data = present_row(table.resource, row_to_dict(row))
        await attach_relations(conn, table.resource, [data])
    return data


async def attach_relations(conn: asyncpg.Connection, resource: str, rows: list[dict[str, Any]]) -> None:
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
        for item in fetched:
            data = present_row(child, row_to_dict(item))
            grouped.setdefault(str(data.get(fk)), []).append(data)
        for row in rows:
            row[child] = grouped.get(str(row.get(fk)), [])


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
            row = normalize_row(resource, raw, table)
            if table.has_domain:
                requested = str(row.get("domain_uuid") or domain_uuid or principal.domain_uuid)
                if requested != principal.domain_uuid and not (
                    principal.can("domain_add") or principal.can("domain_edit")
                ):
                    requested = principal.domain_uuid
                row["domain_uuid"] = requested
            pk = row.get(table.primary_key) or str(uuid.uuid4())
            row[table.primary_key] = pk
            exists = await conn.fetchval(
                f"select 1 from {table.name} where {table.primary_key} = $1",
                pk,
            )
            if not exists and resource == "devices":
                mac_column = "device_address" if "device_address" in table.columns else "device_mac_address"
                mac = row.get(mac_column)
                if mac and table.has_domain:
                    existing_pk = await conn.fetchval(
                        f"select {table.primary_key} from {table.name} where domain_uuid = $1 and {mac_column} = $2",
                        row.get("domain_uuid"),
                        mac,
                    )
                    if existing_pk:
                        pk = str(existing_pk)
                        row[table.primary_key] = pk
                        exists = True
            action = "edit" if exists else "add"
            principal.require(f"{_stem(resource)}_{action}")
            if exists:
                assignments = []
                args: list[Any] = []
                for column, value in row.items():
                    if column == table.primary_key:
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
            stored = present_row(
                resource,
                row_to_dict(await conn.fetchrow(f"select * from {table.name} where {table.primary_key} = $1", pk)),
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
                    filled.append(item)
                if filled:
                    nested_written = await upsert_payload(
                        {child: filled},
                        principal,
                        stored.get("domain_uuid"),
                        conn,
                    )
                    stored[child] = nested_written.get(child, [])
        written[resource] = saved
    return written


def _stem(resource: str) -> str:
    from fusionpbx_api.schema import permission_stem

    return permission_stem(resource)


async def delete_row(table: Table, item_uuid: str, principal: Principal, domain_uuid: str | None) -> None:
    principal.require(f"{_stem(table.resource)}_delete")
    clauses = [f"{table.primary_key} = $1"]
    args: list[Any] = [item_uuid]
    if table.has_domain:
        if domain_uuid:
            if domain_uuid != principal.domain_uuid and not principal.can("domain_view"):
                raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
            args.append(domain_uuid)
            clauses.append(f"domain_uuid = ${len(args)}")
        elif not principal.can("domain_view"):
            args.append(principal.domain_uuid)
            clauses.append(f"domain_uuid = ${len(args)}")
    async with acquire() as conn:
        row = await conn.fetchrow(f"select * from {table.name} where {' and '.join(clauses)}", *args)
        if row is None:
            raise ApiError(404, "Not found")
        data = row_to_dict(row)
        if table.resource == "destinations" and data.get("dialplan_uuid"):
            await conn.execute("delete from v_dialplan_details where dialplan_uuid = $1", data["dialplan_uuid"])
            await conn.execute("delete from v_dialplans where dialplan_uuid = $1", data["dialplan_uuid"])
        if table.resource == "dialplans":
            await conn.execute("delete from v_dialplan_details where dialplan_uuid = $1", item_uuid)
        if table.resource == "ivr_menus":
            await conn.execute("delete from v_ivr_menu_options where ivr_menu_uuid = $1", item_uuid)
        if table.resource == "ring_groups":
            await conn.execute("delete from v_ring_group_destinations where ring_group_uuid = $1", item_uuid)
            await conn.execute("delete from v_ring_group_users where ring_group_uuid = $1", item_uuid)
        await conn.execute(f"delete from {table.name} where {' and '.join(clauses)}", *args)
        Cache().invalidate_write(table.resource, data)
        from fusionpbx_api.media import delete_media

        delete_media(table.resource, data)
