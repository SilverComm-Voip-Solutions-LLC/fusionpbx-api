from typing import Any

from fusionpbx_api.db import acquire
from fusionpbx_api.errors import ApiError

TRUE_VALUES = {"1", "true", "t", "yes", "on"}


def setting_value(name: Any, value: Any) -> Any:
    kind = str(name or "")
    text = "" if value is None else str(value)
    if kind == "boolean":
        return text.strip().lower() in TRUE_VALUES
    return text


def apply_rows(target: dict[str, dict[str, Any]], rows: list[Any], prefix: str, replace_arrays: bool) -> None:
    if replace_arrays:
        for row in rows:
            if str(row[f"{prefix}_name"] or "") == "array":
                category = str(row[f"{prefix}_category"] or "")
                subcategory = str(row[f"{prefix}_subcategory"] or "")
                target.setdefault(category, {})[subcategory] = []
    for row in rows:
        value = row[f"{prefix}_value"]
        if value in (None, ""):
            continue
        category = str(row[f"{prefix}_category"] or "")
        subcategory = str(row[f"{prefix}_subcategory"] or "")
        name = str(row[f"{prefix}_name"] or "")
        bucket = target.setdefault(category, {})
        if name == "array":
            current = bucket.get(subcategory)
            if not isinstance(current, list):
                current = []
                bucket[subcategory] = current
            current.append(str(value))
        else:
            bucket[subcategory] = setting_value(name, value)


async def parent_domain_uuid(conn: Any, domain_uuid: str) -> str | None:
    parent = await conn.fetchval(
        "select domain_parent_uuid from v_domains where domain_uuid = $1",
        domain_uuid,
    )
    return str(parent) if parent else None


async def resolved_settings(domain_uuid: str, category: str | None = None) -> dict[str, Any]:
    async with acquire() as conn:
        domain = await conn.fetchrow(
            "select domain_uuid, domain_name from v_domains where domain_uuid = $1",
            domain_uuid,
        )
        if domain is None:
            raise ApiError(404, "Domain not found")
        default_sql = """
            select default_setting_category, default_setting_subcategory,
                   default_setting_name, default_setting_value, default_setting_order
            from v_default_settings
            where default_setting_enabled = true
        """
        args: list[Any] = []
        if category:
            default_sql += " and default_setting_category = $1"
            args.append(category)
        default_sql += " order by default_setting_order asc nulls last"
        defaults = await conn.fetch(default_sql, *args)
        settings: dict[str, dict[str, Any]] = {}
        apply_rows(settings, defaults, "default_setting", replace_arrays=False)

        chain = [domain_uuid]
        current = domain_uuid
        for _ in range(3):
            parent = await parent_domain_uuid(conn, current)
            if not parent or parent in chain:
                break
            chain.append(parent)
            current = parent
        for current in reversed(chain):
            domain_sql = """
                select domain_setting_category, domain_setting_subcategory,
                       domain_setting_name, domain_setting_value, domain_setting_order
                from v_domain_settings
                where domain_uuid = $1 and domain_setting_enabled = true
            """
            domain_args: list[Any] = [current]
            if category:
                domain_sql += " and domain_setting_category = $2"
                domain_args.append(category)
            domain_sql += " order by domain_setting_order asc nulls last"
            apply_rows(settings, await conn.fetch(domain_sql, *domain_args), "domain_setting", replace_arrays=True)

    if category:
        settings = {category: settings.get(category, {})}
    return {
        "domain_uuid": str(domain["domain_uuid"]),
        "domain_name": domain["domain_name"],
        "settings": settings,
    }
