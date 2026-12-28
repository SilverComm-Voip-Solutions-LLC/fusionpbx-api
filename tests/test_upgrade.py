import asyncio
import os
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime
from decimal import Decimal

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient

from fusionpbx_api import db
from fusionpbx_api.dialplans import db_value, seed_domain_dialplans
from fusionpbx_api.main import app
from fusionpbx_api.settings import get_settings

DSN = os.environ.get(
    "FUSIONPBX_API_DATABASE_DSN", "postgresql://fusionpbx:fusionpbx@127.0.0.1:55432/fusionpbx"
)
KEY = "verify-api-key-32-characters-ok"
INBOUND_APP = "c03b422e-13a8-bd1b-e42b-b6b9b4d27ce4"

VARIABLES = "9f356fe7-8cf8-4c14-8fe2-6daf89304458"
EAVESDROP = "e944af7e-8fcc-429b-a32f-0dcdce1585d8"
GLOBAL_APP = "6b4e6f0a-1d1e-4c55-9a51-3f0f2f3f8a10"

TEMPLATES = {
    "020_domain-variables.xml": f"""
<extension name="domain-variables" number="" context="${{domain_name}}" continue="true"
  app_uuid="{VARIABLES}" order="20">
  <condition>
    <action application="set" data="operator=1000" inline="true" enabled="true"/>
  </condition>
</extension>""",
    "260_eavesdrop.xml": f"""
<extension name="eavesdrop" number="*33[ext]" context="${{domain_name}}" continue="false"
  app_uuid="{EAVESDROP}" enabled="false" order="260">
  <condition field="${{user_exists}}" expression="^true$" break="never"/>
  <condition field="destination_number" expression="^\\*33(\\d{{2,7}})$">
    <action application="set" data="pin_number={{v_pin_number}}"/>
    <action application="set" data="music=$${{hold_music}}"/>
    <action application="set" data="skipped=true" enabled="false"/>
    <anti-action application="hangup" data=""/>
  </condition>
</extension>""",
    "010_global.xml": f"""
<extension name="global_only" context="global" global="true" app_uuid="{GLOBAL_APP}" order="10">
  <condition><action application="set" data="x=1"/></condition>
</extension>""",
}


@pytest.fixture
async def env(monkeypatch, tmp_path):
    templates = tmp_path / "templates"
    templates.mkdir()
    for name, body in TEMPLATES.items():
        (templates / name).write_text(body.strip())
    cache = tmp_path / "cache"
    cache.mkdir()
    monkeypatch.setenv("FUSIONPBX_API_DATABASE_DSN", DSN)
    monkeypatch.setenv("FUSIONPBX_API_DIALPLAN_TEMPLATE_DIR", str(templates))
    monkeypatch.setenv("FUSIONPBX_API_CACHE_DIR", str(cache))
    get_settings.cache_clear()
    await db.disconnect()

    conn = await asyncpg.connect(DSN)
    domain_uuid = uuid.uuid4()
    domain_name = f"seed-{domain_uuid.hex[:8]}.example"
    await conn.execute(
        "insert into v_domains (domain_uuid, domain_name, domain_enabled) values ($1, $2, true)",
        domain_uuid,
        domain_name,
    )
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client, conn, domain_uuid, domain_name
    finally:
        await conn.execute("delete from v_dialplan_details where domain_uuid = $1", domain_uuid)
        await conn.execute("delete from v_dialplans where domain_uuid = $1", domain_uuid)
        await conn.execute("delete from v_domains where domain_uuid = $1", domain_uuid)
        await conn.close()
        await db.disconnect()
        get_settings.cache_clear()


async def upgrade(client, domain_uuid):
    response = await client.get(f"/app/api/7/upgrade?key={KEY}&domain_uuid={domain_uuid}")
    assert response.status_code == 200, response.text


async def dialplans(conn, domain_uuid):
    rows = await conn.fetch(
        "select * from v_dialplans where domain_uuid = $1 order by dialplan_order, dialplan_name",
        domain_uuid,
    )
    return [dict(row) for row in rows]


async def details(conn, dialplan_uuid):
    rows = await conn.fetch(
        """
        select * from v_dialplan_details where dialplan_uuid = $1
        order by dialplan_detail_group, dialplan_detail_order
        """,
        dialplan_uuid,
    )
    return [dict(row) for row in rows]


async def test_upgrade_seeds_default_dialplans(env):
    client, conn, domain_uuid, domain_name = env
    await upgrade(client, domain_uuid)

    rows = await dialplans(conn, domain_uuid)
    assert [row["dialplan_name"] for row in rows] == ["domain-variables", "eavesdrop"]
    variables, eavesdrop = rows
    assert variables["dialplan_context"] == domain_name
    assert variables["dialplan_number"] is None
    assert variables["dialplan_continue"] is True
    assert variables["dialplan_enabled"] is True
    assert variables["dialplan_order"] == Decimal(20)
    assert eavesdrop["dialplan_enabled"] is False
    assert eavesdrop["dialplan_continue"] is False
    for row in rows:
        assert isinstance(row["insert_date"], datetime)
        xml = ET.fromstring(row["dialplan_xml"])
        assert xml.get("uuid") == str(row["dialplan_uuid"])

    stored = await details(conn, eavesdrop["dialplan_uuid"])
    assert [row["dialplan_detail_tag"] for row in stored] == [
        "condition",
        "condition",
        "action",
        "action",
        "action",
        "anti-action",
    ]
    assert all(isinstance(row["insert_date"], datetime) for row in stored)
    assert all(row["domain_uuid"] == domain_uuid for row in stored)
    pin = stored[2]["dialplan_detail_data"].removeprefix("pin_number=")
    assert pin.isdigit() and len(pin) == 8
    assert stored[3]["dialplan_detail_data"] == "music=$${hold_music}"
    assert stored[4]["dialplan_detail_enabled"] is False

    xml = eavesdrop["dialplan_xml"]
    assert 'expression="^\\*33(\\d{2,7})$"' in xml
    assert 'data="music=${hold_music}"' in xml
    assert "skipped=true" not in xml
    assert "<anti-action" in xml


async def test_upgrade_fills_missing_dialplans_beside_inbound_routes(env):
    client, conn, domain_uuid, domain_name = env
    inbound = uuid.uuid4()
    custom = uuid.uuid4()
    await conn.execute(
        """
        insert into v_dialplans (dialplan_uuid, domain_uuid, app_uuid, dialplan_context,
          dialplan_name, dialplan_number, dialplan_xml, dialplan_order, dialplan_enabled)
        values ($1, $2, $3, 'public', '15551212', '15551212', '<extension name="15551212"/>', 100, true),
               ($4, $2, $5, $6, 'domain-variables', null, '<extension name="custom"/>', 20, false)
        """,
        inbound,
        domain_uuid,
        uuid.UUID(INBOUND_APP),
        custom,
        uuid.UUID(VARIABLES),
        domain_name,
    )
    before = {row["dialplan_uuid"]: row for row in await dialplans(conn, domain_uuid)}

    await upgrade(client, domain_uuid)
    after = {row["dialplan_uuid"]: row for row in await dialplans(conn, domain_uuid)}
    assert len(after) == 3
    assert after[inbound] == before[inbound]
    assert after[custom] == before[custom]
    added = [row for key, row in after.items() if key not in before]
    assert [row["dialplan_name"] for row in added] == ["eavesdrop"]

    count = await conn.fetchval(
        "select count(*) from v_dialplan_details where domain_uuid = $1", domain_uuid
    )
    await upgrade(client, domain_uuid)
    again = {row["dialplan_uuid"]: row for row in await dialplans(conn, domain_uuid)}
    assert again == after
    assert count == await conn.fetchval(
        "select count(*) from v_dialplan_details where domain_uuid = $1", domain_uuid
    )


async def test_concurrent_seeding_does_not_duplicate(env):
    _, conn, domain_uuid, _ = env
    await asyncio.gather(*(seed_domain_dialplans(str(domain_uuid)) for _ in range(4)))
    assert len(await dialplans(conn, domain_uuid)) == 2


async def test_upgrade_reads_installed_fusionpbx_templates(env, monkeypatch, tmp_path):
    client, conn, domain_uuid, _ = env
    root = tmp_path / "fusionpbx"
    installed = root / "app" / "dialplans" / "resources" / "switch" / "conf" / "dialplan"
    installed.mkdir(parents=True)
    name = "020_domain-variables.xml"
    (installed / name).write_text(TEMPLATES[name].strip())
    monkeypatch.delenv("FUSIONPBX_API_DIALPLAN_TEMPLATE_DIR")
    monkeypatch.setenv("FUSIONPBX_API_FUSIONPBX_DIR", str(root))
    get_settings.cache_clear()

    await upgrade(client, domain_uuid)
    assert [row["dialplan_name"] for row in await dialplans(conn, domain_uuid)] == [
        "domain-variables"
    ]


async def test_upgrade_fails_without_templates(env, monkeypatch, tmp_path):
    client, conn, domain_uuid, _ = env
    monkeypatch.delenv("FUSIONPBX_API_DIALPLAN_TEMPLATE_DIR")
    monkeypatch.setenv("FUSIONPBX_API_FUSIONPBX_DIR", str(tmp_path / "missing"))
    get_settings.cache_clear()

    response = await client.get(f"/app/api/7/upgrade?key={KEY}&domain_uuid={domain_uuid}")
    assert response.status_code == 503, response.text
    assert await dialplans(conn, domain_uuid) == []


def test_db_value_matches_column_types():
    stamp = db_value("2024-08-30T21:29:04.381758+00:00", "timestamp with time zone")
    assert isinstance(stamp, datetime)
    assert db_value(True, "text") == "true"
    assert db_value("false", "boolean") is False
    assert db_value(20, "numeric") == Decimal(20)
    assert isinstance(db_value(VARIABLES, "uuid"), uuid.UUID)
