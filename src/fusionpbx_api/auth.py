from dataclasses import dataclass

from fastapi import Request

from fusionpbx_api.db import acquire
from fusionpbx_api.errors import ApiError


@dataclass(frozen=True)
class Principal:
    user_uuid: str
    domain_uuid: str
    username: str
    permissions: frozenset[str]
    groups: frozenset[str]

    def can(self, permission: str) -> bool:
        if "superadmin" in self.groups:
            return True
        return permission in self.permissions

    def require(self, permission: str) -> None:
        if not self.can(permission):
            raise ApiError(403, f"Forbidden, does not have the '{permission}' permission.")


def extract_key(request: Request) -> str:
    key = request.query_params.get("key")
    if key:
        return key
    header = request.headers.get("authorization", "")
    if header.lower().startswith("basic "):
        return header.split(" ", 1)[1].strip()
    raise ApiError(401, "Unauthorized")


async def authenticate(request: Request) -> Principal:
    key = extract_key(request)
    async with acquire() as conn:
        user = await conn.fetchrow(
            """
            select user_uuid, domain_uuid, username, user_enabled
            from v_users
            where api_key = $1
            """,
            key,
        )
        enabled = None if user is None else user["user_enabled"]
        if user is None or enabled is False or str(enabled).strip().lower() in {"false", "f", "0"}:
            raise ApiError(401, "Unauthorized")
        groups = await conn.fetch(
            "select group_name from v_user_groups where user_uuid = $1",
            user["user_uuid"],
        )
        group_names = frozenset(row["group_name"] for row in groups if row["group_name"])
        perms = await conn.fetch(
            """
            select distinct gp.permission_name
            from v_user_groups ug
            join v_group_permissions gp
              on gp.group_name = ug.group_name
            where ug.user_uuid = $1
              and (gp.permission_assigned is null or gp.permission_assigned::text in ('true', 't', '1'))
            """,
            user["user_uuid"],
        )
    return Principal(
        user_uuid=str(user["user_uuid"]),
        domain_uuid=str(user["domain_uuid"]),
        username=user["username"],
        permissions=frozenset(row["permission_name"] for row in perms if row["permission_name"]),
        groups=group_names,
    )
