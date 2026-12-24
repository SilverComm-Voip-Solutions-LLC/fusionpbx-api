import uuid

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient

from fusionpbx_api.main import app

DSN = "postgresql://fusionpbx:fusionpbx@127.0.0.1:55432/fusionpbx"
KEY = "verify-api-key-32-characters-ok"
DOMAIN = "11111111-1111-1111-1111-111111111111"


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


def group_named(payload: dict, name: str) -> dict:
    return next(group for group in payload["groups"] if group["name"] == name)


@pytest.mark.asyncio
async def test_get_destinations_keeps_legacy_list_and_adds_catalog(client):
    extension_uuid = str(uuid.uuid4())
    ring_group_uuid = str(uuid.uuid4())
    voicemail_uuid = str(uuid.uuid4())
    ivr_uuid = str(uuid.uuid4())
    created_ext = await client.post(
        f"/app/api/7/extensions?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "extensions": [
                {
                    "extension_uuid": extension_uuid,
                    "domain_uuid": DOMAIN,
                    "extension": "1101",
                    "password": "catalog-secret",
                    "user_context": "verify.local",
                    "enabled": "true",
                    "description": "Desk",
                }
            ]
        },
    )
    created_rg = await client.post(
        f"/app/api/7/ring_groups?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "ring_groups": [
                {
                    "ring_group_uuid": ring_group_uuid,
                    "domain_uuid": DOMAIN,
                    "ring_group_name": "Sales",
                    "ring_group_extension": "3100",
                    "ring_group_context": "verify.local",
                    "ring_group_enabled": "true",
                }
            ]
        },
    )
    created_vm = await client.post(
        f"/app/api/7/voicemails?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "voicemails": [
                {
                    "voicemail_uuid": voicemail_uuid,
                    "domain_uuid": DOMAIN,
                    "voicemail_id": "1101",
                    "voicemail_password": "9999",
                    "voicemail_enabled": "true",
                    "voicemail_description": "Desk",
                }
            ]
        },
    )
    created_ivr = await client.post(
        f"/app/api/7/ivr_menus?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "ivr_menus": [
                {
                    "ivr_menu_uuid": ivr_uuid,
                    "domain_uuid": DOMAIN,
                    "ivr_menu_name": "Main",
                    "ivr_menu_extension": "2100",
                    "ivr_menu_context": "verify.local",
                    "ivr_menu_enabled": "true",
                }
            ]
        },
    )
    assert created_ext.status_code == 200, created_ext.text
    assert created_rg.status_code == 200, created_rg.text
    assert created_vm.status_code == 200, created_vm.text
    assert created_ivr.status_code == 200, created_ivr.text

    listed = await client.get(f"/app/api/7/get_destinations?key={KEY}&domain_uuid={DOMAIN}")
    assert listed.status_code == 200, listed.text
    payload = listed.json()
    assert any(row["destination"] == "1101" and row["type"] == "extension" for row in payload["destinations"])
    assert any(row["destination"] == "2100" and row["type"] == "ivr" for row in payload["destinations"])
    assert payload["domain_name"] == "verify.local"
    assert payload["select"] == "dialplan"
    assert "password" not in listed.text
    assert "catalog-secret" not in listed.text
    assert "9999" not in listed.text

    extensions = group_named(payload, "extensions")
    desk = next(item for item in extensions["items"] if item["uuid"] == extension_uuid)
    assert desk["action"] == "transfer:1101 XML verify.local"
    assert desk["label"] == "1101 Desk"

    ring_groups = group_named(payload, "ring_groups")
    sales = next(item for item in ring_groups["items"] if item["uuid"] == ring_group_uuid)
    assert sales["action"] == "transfer:3100 XML verify.local"
    assert sales["label"] == "3100 Sales"

    voicemails = group_named(payload, "voicemails")
    mailbox = next(item for item in voicemails["items"] if item["uuid"] == voicemail_uuid)
    assert mailbox["action"] == "transfer:*991101 XML verify.local"

    other = group_named(payload, "other")
    assert any(item["action"] == "transfer:hangup" for item in other["items"])
    assert any(item["action"] == "transfer:*98 XML verify.local" for item in other["items"])
    assert all(group["name"] != "ivr_menus_sub" for group in payload["groups"])

    ivr_only = await client.get(f"/app/api/7/get_destinations?key={KEY}&domain_uuid={DOMAIN}&type=ivr")
    assert ivr_only.status_code == 200, ivr_only.text
    ivr_payload = ivr_only.json()
    assert ivr_payload["destinations"]
    assert all(row["type"] == "ivr" for row in ivr_payload["destinations"])
    assert any(row["destination"] == "2100" for row in ivr_payload["destinations"])

    dialplan_only = await client.get(f"/app/api/7/get_destinations?key={KEY}&domain_uuid={DOMAIN}&type=dialplan")
    assert dialplan_only.status_code == 200
    assert all(row["type"] != "ivr" for row in dialplan_only.json()["destinations"])

    ivr_select = await client.get(
        f"/app/api/7/get_destinations?key={KEY}&domain_uuid={DOMAIN}&select=ivr&group=ring_groups"
    )
    assert ivr_select.status_code == 200, ivr_select.text
    ivr_catalog = ivr_select.json()
    assert ivr_catalog["select"] == "ivr"
    assert [group["name"] for group in ivr_catalog["groups"]] == ["ring_groups"]
    sales_ivr = next(item for item in ivr_catalog["groups"][0]["items"] if item["uuid"] == ring_group_uuid)
    assert sales_ivr["action"] == "menu-exec-app:transfer 3100 XML verify.local"
    assert any(row["type"] == "extension" for row in ivr_catalog["destinations"])

    ivr_actions = await client.get(f"/app/api/7/get_destinations?key={KEY}&domain_uuid={DOMAIN}&select=ivr")
    submenu = group_named(ivr_actions.json(), "ivr_menus_sub")
    assert any(item["action"] == f"menu-sub:{ivr_uuid}" for item in submenu["items"])
    menu_other = group_named(ivr_actions.json(), "ivr_menus_other")
    assert {item["action"] for item in menu_other["items"]} == {"menu-top:", "menu-back:", "menu-exit:"}

    bad_select = await client.get(f"/app/api/7/get_destinations?key={KEY}&select=bridge")
    assert bad_select.status_code == 400
    bad_group = await client.get(f"/app/api/7/get_destinations?key={KEY}&group=not_a_group")
    assert bad_group.status_code == 400

    await client.delete(f"/app/api/7/ivr_menus/{ivr_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    await client.delete(f"/app/api/7/voicemails/{voicemail_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    await client.delete(f"/app/api/7/ring_groups/{ring_group_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    await client.delete(f"/app/api/7/extensions/{extension_uuid}?key={KEY}&domain_uuid={DOMAIN}")

    conn = await asyncpg.connect(DSN)
    leftover = await conn.fetchval("select 1 from v_extensions where extension_uuid = $1", extension_uuid)
    await conn.close()
    assert leftover is None
