from fusionpbx_api.auth import Principal
from fusionpbx_api.errors import ApiError
from fusionpbx_api.schema import GLOBAL_TABLES, permission_stem


SECRET_FIELDS = {
    "users": ("password", "salt", "user_totp_secret"),
    "api_events": ("api_event_http_auth_password",),
}

API_KEY_FIELD = "api_key"


def require_any(principal: Principal, *permissions: str) -> None:
    if any(principal.can(permission) for permission in permissions):
        return
    raise ApiError(403, f"Forbidden, does not have the '{permissions[0]}' permission.")


def can_all_domains(principal: Principal, resource: str) -> bool:
    return principal.can(f"{permission_stem(resource)}_all")


def can_foreign_domain(principal: Principal) -> bool:
    return principal.can("domain_view") or principal.can("domain_select")


def resolve_list_domain(principal: Principal, resource: str, domain_uuid: str | None, all_domains: bool) -> tuple[str | None, bool]:
    if all_domains:
        if not can_all_domains(principal, resource):
            raise ApiError(403, f"Forbidden, does not have the '{permission_stem(resource)}_all' permission.")
        return None, True
    if domain_uuid and domain_uuid != principal.domain_uuid and not can_foreign_domain(principal):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    return domain_uuid or principal.domain_uuid, False


def row_visible(principal: Principal, resource: str, row_domain: str | None, requested_domain: str | None) -> bool:
    if row_domain is None:
        global_permission = GLOBAL_TABLES.get(resource)
        return bool(global_permission and principal.can(global_permission))
    if can_all_domains(principal, resource):
        return True
    if requested_domain:
        if requested_domain != principal.domain_uuid and not can_foreign_domain(principal):
            return False
        return str(row_domain) == requested_domain
    return str(row_domain) == principal.domain_uuid


def writable_domain(principal: Principal, requested: str | None) -> str:
    target = requested or principal.domain_uuid
    if target != principal.domain_uuid and not can_foreign_domain(principal):
        raise ApiError(403, "Forbidden, does not have the 'domain_view' permission.")
    return target


def redact_row(resource: str, row: dict, principal: Principal) -> dict:
    hidden = list(SECRET_FIELDS.get(resource, ()))
    if resource == "users" and not principal.can("api_key"):
        hidden.append(API_KEY_FIELD)
    if not hidden:
        return row
    out = dict(row)
    for field in hidden:
        out.pop(field, None)
    return out


def cdr_limited(principal: Principal) -> bool:
    return not principal.can("xml_cdr_domain") and not principal.can("xml_cdr_all")
