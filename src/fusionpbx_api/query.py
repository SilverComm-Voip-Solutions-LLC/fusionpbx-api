from dataclasses import dataclass

from fusionpbx_api.auth import Principal
from fusionpbx_api.errors import ApiError
from fusionpbx_api.schema import ALIASES, Table


@dataclass
class QuerySpec:
    fields: list[str] | None
    limit: int | None
    offset: int | None
    order_by: str | None
    filters: dict[str, str]
    ranges: dict[str, tuple[str, str]]
    domain_uuid: str | None
    all_domains: bool


def parse_query(params: dict[str, list[str]], principal: Principal, table: Table) -> QuerySpec:
    flat = {key: values[-1] for key, values in params.items() if values}
    fields = None
    aliases = ALIASES.get(table.resource, {})
    field_parts: list[str] = []
    if "fields" in flat:
        field_parts.extend(part.strip() for part in flat["fields"].split(","))
    field_parts.extend(params.get("fields[]", []))
    if field_parts:
        fields = []
        for name in field_parts:
            name = name.strip()
            if not name:
                continue
            column = aliases.get(name, name)
            if column not in table.columns:
                raise ApiError(400, f"Unknown field {name}")
            fields.append(column)
    limit = int(flat["limit"]) if flat.get("limit") else None
    offset = int(flat["offset"]) if flat.get("offset") else None
    order_by = flat.get("order_by")
    if order_by:
        parts = order_by.split()
        column = aliases.get(parts[0], parts[0])
        direction = parts[1].lower() if len(parts) == 2 else "asc"
        if column not in table.columns or direction not in {"asc", "desc"} or len(parts) > 2:
            raise ApiError(400, f"Unknown order field {order_by}")
        order_by = f"{column} {direction}"
    domain_uuid = flat.get("domain_uuid")
    all_domains = domain_uuid == "all"
    from fusionpbx_api.schema import permission_stem

    if all_domains and not (
        principal.can("domain_view") or principal.can(f"{permission_stem(table.resource)}_all")
    ):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    if domain_uuid and not all_domains and domain_uuid != principal.domain_uuid and not principal.can("domain_view"):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    if not domain_uuid:
        domain_uuid = principal.domain_uuid
    filters: dict[str, str] = {}
    ranges: dict[str, tuple[str, str]] = {}
    reserved = {"key", "fields", "fields[]", "limit", "offset", "order_by", "domain_uuid"}
    for key, values in params.items():
        if key in reserved or key.endswith("[]"):
            continue
        column = aliases.get(key, key)
        if column in table.columns and values:
            filters[column] = values[-1]
    for key, values in params.items():
        if key.endswith("[]") and len(values) >= 2:
            column = key[:-2]
            if column in table.columns:
                ranges[column] = (values[0], values[1])
    return QuerySpec(fields, limit, offset, order_by, filters, ranges, domain_uuid, all_domains)
