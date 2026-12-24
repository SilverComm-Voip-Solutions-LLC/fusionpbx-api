import uuid

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient

from fusionpbx_api.main import app

DSN = "postgresql://fusionpbx:fusionpbx@127.0.0.1:55432/fusionpbx"
KEY = "verify-api-key-32-characters-ok"
DOMAIN = "11111111-1111-1111-1111-111111111111"
OTHER_DOMAIN = "99999999-9999-9999-9999-999999999999"
DOMAIN_KEY = "domain-settings-key-32-characters"
USER_UUID = "dddddddd-dddd-dddd-dddd-dddddddddddd"
GROUP_NAME = "domain-settings-group"


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setenv("FUSIONPBX_API_DATABASE_DSN", DSN)
    from fusionpbx_api.settings import get_settings

    get_settings.cache_clear()
    from fusionpbx_api import db

    await db.disconnect()
    transport = ASGITransport(app=app)
    async with app.router.lifespan_context(app), AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await db.disconnect()
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_global_and_domain_settings_round_trip(client):
    default_uuid = str(uuid.uuid4())
    domain_uuid = str(uuid.uuid4())
    array_default = str(uuid.uuid4())
    array_domain = str(uuid.uuid4())
    subcategory = f"select_mode_{uuid.uuid4().hex[:8]}"
    array_key = f"codecs_{uuid.uuid4().hex[:8]}"
    try:
        created_default = await client.post(
            f"/app/api/7/default_settings?key={KEY}",
            json={
                "default_settings": [
                    {
                        "default_setting_uuid": default_uuid,
                        "default_setting_category": "verify",
                        "default_setting_subcategory": subcategory,
                        "default_setting_name": "text",
                        "default_setting_value": "default",
                        "default_setting_enabled": "true",
                    },
                    {
                        "default_setting_uuid": array_default,
                        "default_setting_category": "verify",
                        "default_setting_subcategory": array_key,
                        "default_setting_name": "array",
                        "default_setting_value": "PCMU",
                        "default_setting_enabled": "true",
                    },
                ]
            },
        )
        assert created_default.status_code == 200, created_default.text
        listed = await client.get(
            f"/app/api/7/default_settings?key={KEY}&default_setting_category=verify&default_setting_subcategory={subcategory}"
        )
        assert listed.status_code == 200, listed.text
        assert any(
            row["default_setting_uuid"] == default_uuid and row["default_setting_value"] == "default"
            for row in listed.json()["default_settings"]
        )
        unscoped = await client.get(
            f"/app/api/7/default_settings?key={KEY}&domain_uuid={DOMAIN}&default_setting_uuid={default_uuid}"
        )
        assert unscoped.status_code == 200, unscoped.text
        assert any(row["default_setting_uuid"] == default_uuid for row in unscoped.json()["default_settings"])

        resolved = await client.get(f"/app/api/7/get_settings?key={KEY}&domain_uuid={DOMAIN}&category=verify")
        assert resolved.status_code == 200, resolved.text
        assert resolved.json()["settings"]["verify"][subcategory] == "default"
        assert resolved.json()["settings"]["verify"][array_key] == ["PCMU"]

        created_domain = await client.post(
            f"/app/api/7/domain_settings?key={KEY}&domain_uuid={DOMAIN}",
            json={
                "domain_settings": [
                    {
                        "domain_setting_uuid": domain_uuid,
                        "domain_uuid": DOMAIN,
                        "domain_setting_category": "verify",
                        "domain_setting_subcategory": subcategory,
                        "domain_setting_name": "text",
                        "domain_setting_value": "dynamic",
                        "domain_setting_enabled": "true",
                    },
                    {
                        "domain_setting_uuid": array_domain,
                        "domain_uuid": DOMAIN,
                        "domain_setting_category": "verify",
                        "domain_setting_subcategory": array_key,
                        "domain_setting_name": "array",
                        "domain_setting_value": "PCMA",
                        "domain_setting_enabled": "true",
                    },
                ]
            },
        )
        assert created_domain.status_code == 200, created_domain.text
        overridden = await client.get(f"/app/api/7/get_settings?key={KEY}&category=verify")
        assert overridden.status_code == 200, overridden.text
        assert overridden.json()["domain_name"] == "verify.local"
        assert overridden.json()["settings"]["verify"][subcategory] == "dynamic"
        assert overridden.json()["settings"]["verify"][array_key] == ["PCMA"]

        updated = await client.post(
            f"/app/api/7/default_settings?key={KEY}",
            json={"default_settings": [{"default_setting_uuid": default_uuid, "default_setting_value": "inline"}]},
        )
        assert updated.status_code == 200, updated.text
        fetched = await client.get(f"/app/api/7/default_settings/{default_uuid}?key={KEY}")
        assert fetched.status_code == 200
        assert fetched.json()[0]["default_setting_value"] == "inline"
        still_overridden = await client.get(f"/app/api/7/get_settings?key={KEY}&category=verify")
        assert still_overridden.json()["settings"]["verify"][subcategory] == "dynamic"

        deleted_domain = await client.delete(f"/app/api/7/domain_settings/{domain_uuid}?key={KEY}&domain_uuid={DOMAIN}")
        assert deleted_domain.status_code == 200
        await client.delete(f"/app/api/7/domain_settings/{array_domain}?key={KEY}&domain_uuid={DOMAIN}")
        restored = await client.get(f"/app/api/7/get_settings?key={KEY}&category=verify")
        assert restored.json()["settings"]["verify"][subcategory] == "inline"
        assert restored.json()["settings"]["verify"][array_key] == ["PCMU"]

        deleted_default = await client.delete(f"/app/api/7/default_settings/{default_uuid}?key={KEY}")
        assert deleted_default.status_code == 200
        gone = await client.get(f"/app/api/7/default_settings/{default_uuid}?key={KEY}")
        assert gone.status_code == 404
    finally:
        await client.delete(f"/app/api/7/domain_settings/{domain_uuid}?key={KEY}&domain_uuid={DOMAIN}")
        await client.delete(f"/app/api/7/domain_settings/{array_domain}?key={KEY}&domain_uuid={DOMAIN}")
        await client.delete(f"/app/api/7/default_settings/{default_uuid}?key={KEY}")
        await client.delete(f"/app/api/7/default_settings/{array_default}?key={KEY}")


@pytest.mark.asyncio
async def test_domain_key_cannot_change_global_or_foreign_settings(client):
    own_uuid = str(uuid.uuid4())
    foreign_uuid = str(uuid.uuid4())
    conn = await asyncpg.connect(DSN)
    try:
        await conn.execute(
            """
            insert into v_domains (domain_uuid, domain_name, domain_enabled)
            values ($1, 'other-settings.example', true)
            on conflict (domain_uuid) do nothing
            """,
            OTHER_DOMAIN,
        )
        await conn.execute(
            """
            insert into v_users (user_uuid, domain_uuid, username, user_enabled, api_key)
            values ($1, $2, 'settings-admin', true, $3)
            on conflict (user_uuid) do update set api_key = excluded.api_key, user_enabled = true
            """,
            USER_UUID,
            DOMAIN,
            DOMAIN_KEY,
        )
        await conn.execute("delete from v_user_groups where user_uuid = $1", USER_UUID)
        await conn.execute(
            """
            insert into v_user_groups (user_group_uuid, domain_uuid, group_name, user_uuid)
            values ($1, $2, $3, $4)
            """,
            str(uuid.uuid4()),
            DOMAIN,
            GROUP_NAME,
            USER_UUID,
        )
        await conn.execute("delete from v_group_permissions where group_name = $1", GROUP_NAME)
        for permission in (
            "domain_setting_view",
            "domain_setting_add",
            "domain_setting_edit",
            "domain_setting_delete",
        ):
            await conn.execute(
                """
                insert into v_group_permissions (
                  group_permission_uuid, domain_uuid, permission_name, permission_assigned, group_name
                ) values ($1, null, $2, 'true', $3)
                """,
                str(uuid.uuid4()),
                permission,
                GROUP_NAME,
            )
        await conn.execute(
            """
            insert into v_domain_settings (
              domain_uuid, domain_setting_uuid, domain_setting_category, domain_setting_subcategory,
              domain_setting_name, domain_setting_value, domain_setting_enabled
            ) values ($1, $2, 'verify', 'foreign_only', 'text', 'secret', true)
            """,
            OTHER_DOMAIN,
            foreign_uuid,
        )
    finally:
        await conn.close()

    try:
        denied_global = await client.get(f"/app/api/7/default_settings?key={DOMAIN_KEY}")
        assert denied_global.status_code == 403
        denied_write = await client.post(
            f"/app/api/7/default_settings?key={DOMAIN_KEY}",
            json={
                "default_settings": [
                    {
                        "default_setting_uuid": str(uuid.uuid4()),
                        "default_setting_category": "verify",
                        "default_setting_subcategory": "blocked",
                        "default_setting_name": "text",
                        "default_setting_value": "nope",
                        "default_setting_enabled": "true",
                    }
                ]
            },
        )
        assert denied_write.status_code == 403

        created = await client.post(
            f"/app/api/7/domain_settings?key={DOMAIN_KEY}",
            json={
                "domain_settings": [
                    {
                        "domain_setting_uuid": own_uuid,
                        "domain_setting_category": "verify",
                        "domain_setting_subcategory": "own_only",
                        "domain_setting_name": "text",
                        "domain_setting_value": "mine",
                        "domain_setting_enabled": "true",
                    }
                ]
            },
        )
        assert created.status_code == 200, created.text
        listed = await client.get(f"/app/api/7/domain_settings?key={DOMAIN_KEY}")
        assert listed.status_code == 200
        ids = {row["domain_setting_uuid"] for row in listed.json()["domain_settings"]}
        assert own_uuid in ids
        assert foreign_uuid not in ids

        foreign_list = await client.get(f"/app/api/7/domain_settings?key={DOMAIN_KEY}&domain_uuid={OTHER_DOMAIN}")
        assert foreign_list.status_code == 403
        foreign_get = await client.get(f"/app/api/7/domain_settings/{foreign_uuid}?key={DOMAIN_KEY}")
        assert foreign_get.status_code == 404
        foreign_resolved = await client.get(f"/app/api/7/get_settings?key={DOMAIN_KEY}&domain_uuid={OTHER_DOMAIN}")
        assert foreign_resolved.status_code == 403

        resolved = await client.get(f"/app/api/7/get_settings?key={DOMAIN_KEY}&category=verify")
        assert resolved.status_code == 200, resolved.text
        assert resolved.json()["settings"]["verify"]["own_only"] == "mine"
    finally:
        await client.delete(f"/app/api/7/domain_settings/{own_uuid}?key={DOMAIN_KEY}")
        conn = await asyncpg.connect(DSN)
        await conn.execute("delete from v_domain_settings where domain_setting_uuid = $1", foreign_uuid)
        await conn.execute("delete from v_group_permissions where group_name = $1", GROUP_NAME)
        await conn.execute("delete from v_user_groups where user_uuid = $1", USER_UUID)
        await conn.execute("delete from v_users where user_uuid = $1", USER_UUID)
        await conn.close()
