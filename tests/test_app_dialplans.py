import os
import uuid
import xml.etree.ElementTree as ET

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient

from fusionpbx_api.main import app

DSN = os.environ.get("FUSIONPBX_API_DATABASE_DSN", "postgresql://fusionpbx:fusionpbx@127.0.0.1:55432/fusionpbx")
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
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac
    await db.disconnect()
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_time_condition_write_dialplan_round_trip(client):
    item_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/time_conditions?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "time_conditions": [
                {
                    "write_dialplan": True,
                    "time_condition_uuid": item_uuid,
                    "domain_uuid": DOMAIN,
                    "time_condition_name": "Office hours",
                    "time_condition_extension": "6123",
                    "time_condition_enabled": "true",
                    "hours": [{"wday": "2-6", "time_of_day": "08:00-17:00"}],
                    "time_condition_action": "transfer:2000 XML verify.local",
                    "time_condition_anti_action": "transfer:2001 XML verify.local",
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    row = created.json()["time_conditions"][0]
    assert row["dialplan_uuid"] == item_uuid
    assert row["dialplan_xml"]
    assert "6123" in row["dialplan_xml"]
    assert "minute-of-day" in row["dialplan_xml"]
    ET.fromstring(row["dialplan_xml"])
    assert row["dialplan_details"]
    listed = await client.get(f"/app/api/7/time_conditions/{item_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert listed.status_code == 200
    assert listed.json()[0]["time_condition_anti_action"].startswith("transfer:")

    updated = await client.post(
        f"/app/api/7/time_conditions/{item_uuid}?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "time_conditions": [
                {
                    "write_dialplan": True,
                    "time_condition_uuid": item_uuid,
                    "time_condition_name": "Office hours updated",
                    "hours": [{"wday": "2-6", "time_of_day": "09:00-18:00"}],
                    "time_condition_action": "transfer:2000 XML verify.local",
                    "time_condition_anti_action": "transfer:1001 XML verify.local",
                }
            ]
        },
    )
    assert updated.status_code == 200, updated.text
    changed = updated.json()["time_conditions"][0]
    assert changed["dialplan_name"] == "Office hours updated"
    assert "Office hours updated" in changed["dialplan_xml"]
    assert "1001" in changed["dialplan_xml"]
    ET.fromstring(changed["dialplan_xml"])

    deleted = await client.delete(f"/app/api/7/time_conditions/{item_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert deleted.status_code == 200
    conn = await asyncpg.connect(DSN)
    gone = await conn.fetchval("select 1 from v_dialplans where dialplan_uuid = $1", item_uuid)
    details = await conn.fetchval("select 1 from v_dialplan_details where dialplan_uuid = $1", item_uuid)
    await conn.close()
    assert gone is None
    assert details is None


@pytest.mark.asyncio
async def test_time_condition_without_write_dialplan_leaves_xml(client):
    item_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/time_conditions?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "time_conditions": [
                {
                    "time_condition_uuid": item_uuid,
                    "domain_uuid": DOMAIN,
                    "time_condition_name": "Manual hours",
                    "time_condition_extension": "6124",
                    "time_condition_enabled": "true",
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    row = created.json()["time_conditions"][0]
    assert not row.get("dialplan_xml")
    assert row["dialplan_details"] == []
    await client.delete(f"/app/api/7/time_conditions/{item_uuid}?key={KEY}&domain_uuid={DOMAIN}")


@pytest.mark.asyncio
async def test_call_flow_write_dialplan_round_trip(client):
    item_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/call_flows?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "call_flows": [
                {
                    "write_dialplan": True,
                    "call_flow_uuid": item_uuid,
                    "domain_uuid": DOMAIN,
                    "call_flow_name": "Night switch",
                    "call_flow_extension": "7000",
                    "call_flow_feature_code": "*30",
                    "call_flow_status": "true",
                    "call_flow_enabled": "true",
                    "call_flow_app": "transfer",
                    "call_flow_data": "2000 XML verify.local",
                    "call_flow_alternate_app": "transfer",
                    "call_flow_alternate_data": "2001 XML verify.local",
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    row = created.json()["call_flows"][0]
    dialplan_uuid = row["dialplan_uuid"]
    assert dialplan_uuid
    conn = await asyncpg.connect(DSN)
    dialplan = await conn.fetchrow("select * from v_dialplans where dialplan_uuid = $1", dialplan_uuid)
    await conn.close()
    assert dialplan is not None
    assert "call_flow.lua" in dialplan["dialplan_xml"]
    assert item_uuid in dialplan["dialplan_xml"]
    assert "7000" in dialplan["dialplan_xml"]
    ET.fromstring(dialplan["dialplan_xml"])

    updated = await client.post(
        f"/app/api/7/call_flows/{item_uuid}?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "call_flows": [
                {
                    "write_dialplan": True,
                    "call_flow_uuid": item_uuid,
                    "call_flow_name": "Night switch 2",
                    "call_flow_extension": "7001",
                    "call_flow_feature_code": "*31",
                    "call_flow_enabled": "false",
                }
            ]
        },
    )
    assert updated.status_code == 200, updated.text
    conn = await asyncpg.connect(DSN)
    dialplan = await conn.fetchrow("select * from v_dialplans where dialplan_uuid = $1", dialplan_uuid)
    await conn.close()
    assert dialplan["dialplan_name"] == "Night switch 2"
    assert dialplan["dialplan_number"] == "7001"
    assert dialplan["dialplan_enabled"] is False
    assert "7001" in dialplan["dialplan_xml"]
    assert "*31" in dialplan["dialplan_xml"] or "\\*31" in dialplan["dialplan_xml"]

    deleted = await client.delete(f"/app/api/7/call_flows/{item_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert deleted.status_code == 200
    conn = await asyncpg.connect(DSN)
    gone_flow = await conn.fetchval("select 1 from v_call_flows where call_flow_uuid = $1", item_uuid)
    gone_dialplan = await conn.fetchval("select 1 from v_dialplans where dialplan_uuid = $1", dialplan_uuid)
    gone_details = await conn.fetchval("select 1 from v_dialplan_details where dialplan_uuid = $1", dialplan_uuid)
    await conn.close()
    assert gone_flow is None
    assert gone_dialplan is None
    assert gone_details is None


@pytest.mark.asyncio
async def test_call_flow_without_write_dialplan_writes_row_only(client):
    item_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/call_flows?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "call_flows": [
                {
                    "call_flow_uuid": item_uuid,
                    "domain_uuid": DOMAIN,
                    "call_flow_name": "Row only",
                    "call_flow_extension": "7002",
                    "call_flow_enabled": "true",
                    "call_flow_app": "transfer",
                    "call_flow_data": "2000 XML verify.local",
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    row = created.json()["call_flows"][0]
    assert not row.get("dialplan_uuid")
    await client.delete(f"/app/api/7/call_flows/{item_uuid}?key={KEY}&domain_uuid={DOMAIN}")


@pytest.mark.asyncio
async def test_ivr_write_dialplan_creates_xml(client):
    item_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/ivr_menus?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "ivr_menus": [
                {
                    "write_dialplan": "true",
                    "ivr_menu_uuid": item_uuid,
                    "domain_uuid": DOMAIN,
                    "ivr_menu_name": "Main menu",
                    "ivr_menu_extension": "2000",
                    "ivr_menu_context": "verify.local",
                    "ivr_menu_enabled": "true",
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    dialplan_uuid = created.json()["ivr_menus"][0]["dialplan_uuid"]
    conn = await asyncpg.connect(DSN)
    xml = await conn.fetchval("select dialplan_xml from v_dialplans where dialplan_uuid = $1", dialplan_uuid)
    await conn.close()
    assert xml and "ivr_menu_uuid=" in xml
    ET.fromstring(xml)
    deleted = await client.delete(f"/app/api/7/ivr_menus/{item_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert deleted.status_code == 200
    conn = await asyncpg.connect(DSN)
    gone = await conn.fetchval("select 1 from v_dialplans where dialplan_uuid = $1", dialplan_uuid)
    await conn.close()
    assert gone is None


def test_time_condition_xml_from_details():
    from fusionpbx_api.dialplan_xml import xml_from_details
    from fusionpbx_api.time_conditions import build_details

    dialplan_uuid = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
    details = build_details(
        "11111111-1111-1111-1111-111111111111",
        dialplan_uuid,
        "6123",
        [{"wday": "2-6", "time_of_day": "08:00-17:00"}],
        "transfer:2000 XML verify.local",
        "transfer:2001 XML verify.local",
    )
    xml = xml_from_details(
        {
            "dialplan_uuid": dialplan_uuid,
            "dialplan_name": "Office hours",
            "dialplan_continue": False,
        },
        details,
    )
    root = ET.fromstring(xml)
    assert root.tag == "extension"
    assert "minute-of-day=\"481-1020\"" in xml
    assert "transfer" in xml
