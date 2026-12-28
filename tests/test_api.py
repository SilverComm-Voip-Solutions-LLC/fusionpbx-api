import os
import uuid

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
async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_rejects_missing_key(client):
    response = await client.get("/app/api/7/extensions")
    assert response.status_code == 401
    assert response.json()["code"] == "401"


@pytest.mark.asyncio
async def test_extension_round_trip(client):
    extension_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/extensions?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "extensions": [
                {
                    "extension_uuid": extension_uuid,
                    "domain_uuid": DOMAIN,
                    "extension": "1001",
                    "password": "secret",
                    "user_context": "verify.local",
                    "enabled": "true",
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    listed = await client.get(f"/app/api/7/extensions?key={KEY}&domain_uuid={DOMAIN}")
    assert listed.status_code == 200
    rows = listed.json()["extensions"]
    assert any(row["extension_uuid"] == extension_uuid and row["extension"] == "1001" for row in rows)
    fetched = await client.get(f"/app/api/7/extensions/{extension_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert fetched.status_code == 200
    assert fetched.json()[0]["extension"] == "1001"
    assert fetched.json()[0]["enabled"] == "true"
    deleted = await client.delete(f"/app/api/7/extensions/{extension_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert deleted.status_code == 200
    conn = await asyncpg.connect(DSN)
    gone = await conn.fetchval("select 1 from v_extensions where extension_uuid = $1", extension_uuid)
    await conn.close()
    assert gone is None


@pytest.mark.asyncio
async def test_md5_plugin(client):
    response = await client.get(f"/app/api/7/md5?key={KEY}&string=abc")
    assert response.status_code == 200
    body = response.json()
    assert body[0]["result"] == "900150983cd24fb0d6963f7d28e17f72"


def test_registration_row_exposes_extension():
    from fusionpbx_api.plugins import present_registration

    row = present_registration({"reg_user": "1001", "realm": "cutover.example", "network_ip": "10.0.0.8", "network_port": "5060"})
    assert row["sip-auth-user"] == "1001"
    assert row["network-ip"] == "10.0.0.8"


def test_permission_stem_matches_table_names():
    from fusionpbx_api.schema import permission_stem

    assert permission_stem("extensions") == "extension"
    assert permission_stem("contact_addresses") == "contact_address"
    assert permission_stem("dialplan_details") == "dialplan_detail"


@pytest.mark.asyncio
async def test_domains_list_without_domain_filter(client):
    response = await client.get(f"/app/api/7/domains?key={KEY}")
    assert response.status_code == 200
    names = [row["domain_name"] for row in response.json()["domains"]]
    assert "verify.local" in names


@pytest.mark.asyncio
async def test_domain_destination_device_flow(client, monkeypatch, tmp_path):
    from fusionpbx_api.settings import get_settings

    (tmp_path / "020_domain-variables.xml").write_text(
        '<extension name="domain-variables" context="${domain_name}" continue="true" '
        'app_uuid="9f356fe7-8cf8-4c14-8fe2-6daf89304458" order="20">'
        '<condition><action application="set" data="operator=1000"/></condition></extension>'
    )
    monkeypatch.setattr(get_settings(), "dialplan_template_dir", str(tmp_path))
    domain_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/domains?key={KEY}",
        json={
            "domains": [
                {
                    "domain_uuid": domain_uuid,
                    "domain_name": "cutover.example",
                    "domain_enabled": "true",
                    "domain_description": "cutover",
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    upgraded = await client.get(f"/app/api/7/upgrade?key={KEY}&domain_uuid={domain_uuid}")
    assert upgraded.status_code == 200, upgraded.text
    dialplans = await client.get(f"/app/api/7/dialplans?key={KEY}&domain_uuid={domain_uuid}")
    assert dialplans.status_code == 200
    seeded = dialplans.json()["dialplans"]
    assert seeded
    assert any(row["dialplan_context"] == "cutover.example" for row in seeded)

    dest_uuid = str(uuid.uuid4())
    dialplan_uuid = str(uuid.uuid4())
    destination = await client.post(
        f"/app/api/7/destinations?key={KEY}&domain_uuid={domain_uuid}",
        json={
            "destinations": [
                {
                    "domain_uuid": domain_uuid,
                    "destination_uuid": dest_uuid,
                    "dialplan_uuid": dialplan_uuid,
                    "destination_type": "inbound",
                    "destination_number": "15551212",
                    "destination_context": "public",
                    "destination_enabled": "true",
                    "destination_type_voice": "1",
                }
            ],
            "dialplans": [
                {
                    "domain_uuid": domain_uuid,
                    "dialplan_uuid": dialplan_uuid,
                    "dialplan_context": "public",
                    "dialplan_name": "15551212",
                    "dialplan_number": "15551212",
                    "dialplan_xml": "<extension name=\"15551212\"/>",
                    "dialplan_enabled": "true",
                }
            ],
        },
    )
    assert destination.status_code == 200, destination.text
    listed = await client.get(f"/app/api/7/destinations?key={KEY}&domain_uuid=all")
    assert any(row["destination_uuid"] == dest_uuid for row in listed.json()["destinations"])

    device_uuid = str(uuid.uuid4())
    line_uuid = str(uuid.uuid4())
    device = await client.post(
        f"/app/api/7/devices?key={KEY}",
        json={
            "devices": [
                {
                    "device_uuid": device_uuid,
                    "domain_uuid": domain_uuid,
                    "device_mac_address": "aabbccddeeff",
                    "device_label": "desk",
                    "device_enabled": "true",
                    "device_lines": [
                        {
                            "device_line_uuid": line_uuid,
                            "device_uuid": device_uuid,
                            "domain_uuid": domain_uuid,
                            "line_number": "1",
                            "user_id": "1001",
                            "enabled": "true",
                        }
                    ],
                }
            ]
        },
    )
    assert device.status_code == 200, device.text
    fetched = await client.get(f"/app/api/7/devices/{device_uuid}?key={KEY}")
    assert fetched.status_code == 200, fetched.text
    row = fetched.json()[0]
    assert row["device_mac_address"] == "aabbccddeeff"
    assert row["device_lines"][0]["device_line_uuid"] == line_uuid

    deleted = await client.delete(f"/app/api/7/destinations/{dest_uuid}?key={KEY}")
    assert deleted.status_code == 200, deleted.text
    conn = await asyncpg.connect(DSN)
    gone = await conn.fetchval("select 1 from v_dialplans where dialplan_uuid = $1", dialplan_uuid)
    await conn.close()
    assert gone is None


@pytest.mark.asyncio
async def test_fields_array_and_gateway_round_trip(client):
    gateway_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/gateways?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "gateways": [
                {
                    "gateway_uuid": gateway_uuid,
                    "domain_uuid": DOMAIN,
                    "gateway": "carrier",
                    "proxy": "sip.example",
                    "enabled": "true",
                    "register": "false",
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    listed = await client.get(
        f"/app/api/7/gateways?key={KEY}&domain_uuid={DOMAIN}&fields[]=gateway_uuid&fields[]=gateway"
    )
    assert listed.status_code == 200, listed.text
    row = next(item for item in listed.json()["gateways"] if item["gateway_uuid"] == gateway_uuid)
    assert row["gateway"] == "carrier"
    assert "proxy" not in row
    deleted = await client.delete(f"/app/api/7/gateways/{gateway_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert deleted.status_code == 200


@pytest.mark.asyncio
async def test_api_key_theme_templates_and_destinations(client, monkeypatch, tmp_path):
    monkeypatch.setenv("FUSIONPBX_API_TEMPLATE_DIR", str(tmp_path))
    (tmp_path / "yealink").mkdir()
    from fusionpbx_api.settings import get_settings

    get_settings.cache_clear()
    conn = await asyncpg.connect(DSN)
    await conn.execute(
        "update v_users set password = $1, salt = $2 where username = 'api'",
        __import__("hashlib").md5(b"saltsecret").hexdigest(),
        "salt",
    )
    await conn.execute(
        """
        insert into v_default_settings (
          default_setting_uuid, default_setting_category, default_setting_subcategory,
          default_setting_value, default_setting_enabled
        ) values ($1, 'theme', 'menu_style', 'inline', true)
        on conflict (default_setting_uuid) do update set default_setting_value = excluded.default_setting_value
        """,
        "55555555-5555-5555-5555-555555555555",
    )
    await conn.close()

    keyed = await client.get("/app/api/7/api_key?username=api&password=secret&domain_name=verify.local")
    assert keyed.status_code == 200, keyed.text
    assert keyed.json()[0]["result"] == KEY

    theme = await client.get(f"/app/api/7/theme?key={KEY}")
    assert theme.status_code == 200, theme.text
    assert theme.json()["menu_style"] == "inline"

    templates = await client.get(f"/app/api/7/device_templates?key={KEY}")
    assert templates.status_code == 200, templates.text
    assert "yealink" in templates.json()["device_templates"]

    extension_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/extensions?key={KEY}&domain_uuid={DOMAIN}",
        json={"extensions": [{"extension_uuid": extension_uuid, "domain_uuid": DOMAIN, "extension": "1008", "enabled": "true"}]},
    )
    assert created.status_code == 200, created.text
    destinations = await client.get(f"/app/api/7/get_destinations?key={KEY}&domain_uuid={DOMAIN}")
    assert destinations.status_code == 200, destinations.text
    assert any(row["destination"] == "1008" for row in destinations.json()["destinations"])
    await client.delete(f"/app/api/7/extensions/{extension_uuid}?key={KEY}&domain_uuid={DOMAIN}")


@pytest.mark.asyncio
async def test_recording_base64_and_cdr_range(client, monkeypatch, tmp_path):
    monkeypatch.setenv("FUSIONPBX_API_RECORDINGS_DIR", str(tmp_path))
    from fusionpbx_api.settings import get_settings

    get_settings.cache_clear()
    recording_uuid = str(uuid.uuid4())
    audio = tmp_path / "menu.wav"
    audio.write_bytes(b"RIFF")
    created = await client.post(
        f"/app/api/7/recordings?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "recordings": [
                {
                    "recording_uuid": recording_uuid,
                    "domain_uuid": DOMAIN,
                    "recording_filename": "menu.wav",
                    "recording_name": "menu",
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    fetched = await client.get(f"/app/api/7/recordings/{recording_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()[0]["recording_base64"] == "UklGRg=="

    cdr_uuid = str(uuid.uuid4())
    conn = await asyncpg.connect(DSN)
    await conn.execute(
        """
        insert into v_xml_cdr (xml_cdr_uuid, domain_uuid, domain_name, context, start_stamp, record_name)
        values ($1, $2, 'verify.local', 'verify.local', '2021-02-10 12:00:00+00', 'call.wav')
        """,
        cdr_uuid,
        DOMAIN,
    )
    await conn.close()
    listed = await client.get(
        f"/app/api/7/xml_cdr?key={KEY}&domain_uuid={DOMAIN}&fields=xml_cdr_uuid,start_stamp"
        "&start_stamp[]=2021-02-01 00:00:00&start_stamp[]=2021-02-25 00:00:00"
    )
    assert listed.status_code == 200, listed.text
    assert any(row["xml_cdr_uuid"] == cdr_uuid for row in listed.json()["xml_cdr"])
    await client.delete(f"/app/api/7/recordings/{recording_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert not audio.exists()


DOMAIN_KEY = "domain-user-key-32-characters-ok"
OTHER_DOMAIN = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
OTHER_KEY = "other-domain-key-32-characters!"


async def seed_domain_user(conn, *, user_uuid, domain_uuid, username, key, group_name, permissions, group_level):
    await conn.execute(
        """
        insert into v_groups (group_uuid, domain_uuid, group_name, group_level)
        values ($1, $2, $3, $4)
        on conflict (group_uuid) do update set group_level = excluded.group_level
        """,
        user_uuid,
        domain_uuid,
        group_name,
        group_level,
    )
    await conn.execute(
        """
        insert into v_users (user_uuid, domain_uuid, username, user_enabled, api_key, password, salt)
        values ($1, $2, $3, true, $4, $5, 'salt')
        on conflict (user_uuid) do update set api_key = excluded.api_key, user_enabled = true
        """,
        user_uuid,
        domain_uuid,
        username,
        key,
        __import__("hashlib").md5(b"saltsecret").hexdigest(),
    )
    await conn.execute("delete from v_user_groups where user_uuid = $1", user_uuid)
    await conn.execute(
        """
        insert into v_user_groups (user_group_uuid, domain_uuid, group_name, user_uuid)
        values ($1, $2, $3, $4)
        """,
        str(uuid.uuid4()),
        domain_uuid,
        group_name,
        user_uuid,
    )
    await conn.execute("delete from v_group_permissions where group_name = $1", group_name)
    for permission in permissions:
        await conn.execute(
            """
            insert into v_group_permissions (
              group_permission_uuid, domain_uuid, permission_name, permission_assigned, group_name
            ) values ($1, null, $2, 'true', $3)
            """,
            str(uuid.uuid4()),
            permission,
            group_name,
        )


@pytest.mark.asyncio
async def test_short_key_and_disabled_user_are_rejected(client):
    short = await client.get("/app/api/7/extensions?key=short-key")
    assert short.status_code == 401
    conn = await asyncpg.connect(DSN)
    await conn.execute("update v_users set user_enabled = false where username = 'api'")
    disabled = await client.get(f"/app/api/7/extensions?key={KEY}")
    lookup = await client.get("/app/api/7/api_key?username=api&password=secret&domain_name=verify.local")
    await conn.execute("update v_users set user_enabled = true where username = 'api'")
    await conn.close()
    assert disabled.status_code == 401
    assert lookup.status_code == 401


@pytest.mark.asyncio
async def test_domain_key_cannot_cross_tenants_or_read_secrets(client):
    conn = await asyncpg.connect(DSN)
    await conn.execute(
        """
        insert into v_domains (domain_uuid, domain_name, domain_enabled)
        values ($1, 'other.example', true)
        on conflict (domain_uuid) do nothing
        """,
        OTHER_DOMAIN,
    )
    await seed_domain_user(
        conn,
        user_uuid="bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
        domain_uuid=DOMAIN,
        username="domain-admin",
        key=DOMAIN_KEY,
        group_name="domain-admin-group",
        group_level=50,
        permissions=[
            "extension_view",
            "extension_add",
            "extension_edit",
            "extension_delete",
            "user_view",
            "user_edit",
            "user_group_add",
            "show_extensions",
            "get_destinations",
            "xml_cdr_view",
            "domain_edit",
        ],
    )
    foreign_uuid = str(uuid.uuid4())
    await conn.execute(
        """
        insert into v_extensions (extension_uuid, domain_uuid, extension, password, enabled)
        values ($1, $2, '1900', 'foreign-secret', true)
        """,
        foreign_uuid,
        OTHER_DOMAIN,
    )
    own_uuid = str(uuid.uuid4())
    await conn.execute(
        """
        insert into v_extensions (extension_uuid, domain_uuid, extension, password, enabled)
        values ($1, $2, '1901', 'own-secret', true)
        """,
        own_uuid,
        DOMAIN,
    )
    await conn.execute(
        """
        insert into v_users (user_uuid, domain_uuid, username, user_enabled, api_key, password)
        values ($1, $2, 'seen-user', true, 'seen-user-api-key-32-characters', 'hash')
        on conflict (user_uuid) do nothing
        """,
        "cccccccc-cccc-cccc-cccc-cccccccccccc",
        DOMAIN,
    )
    await conn.close()

    listed = await client.get(f"/app/api/7/extensions?key={DOMAIN_KEY}&domain_uuid={OTHER_DOMAIN}")
    assert listed.status_code == 403
    stolen = await client.post(
        f"/app/api/7/extensions?key={DOMAIN_KEY}",
        json={"extensions": [{"extension_uuid": foreign_uuid, "extension": "1900", "enabled": "true"}]},
    )
    assert stolen.status_code == 404
    created = await client.post(
        f"/app/api/7/extensions?key={DOMAIN_KEY}",
        json={
            "extensions": [
                {
                    "extension_uuid": str(uuid.uuid4()),
                    "domain_uuid": OTHER_DOMAIN,
                    "extension": "1902",
                    "enabled": "true",
                }
            ]
        },
    )
    assert created.status_code == 403
    shown = await client.get(f"/app/api/7/show_extensions?key={DOMAIN_KEY}&domain_uuid={OTHER_DOMAIN}")
    assert shown.status_code == 403
    destinations = await client.get(f"/app/api/7/get_destinations?key={DOMAIN_KEY}&domain_uuid={OTHER_DOMAIN}")
    assert destinations.status_code == 403
    users = await client.get(f"/app/api/7/users?key={DOMAIN_KEY}")
    assert users.status_code == 200, users.text
    assert users.json()["users"]
    assert all("password" not in row and "api_key" not in row for row in users.json()["users"])
    assigned = await client.post(
        f"/app/api/7/user_groups?key={DOMAIN_KEY}",
        json={
            "user_groups": [
                {
                    "user_group_uuid": str(uuid.uuid4()),
                    "user_uuid": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
                    "group_name": "superadmin",
                }
            ]
        },
    )
    assert assigned.status_code == 403
    cdr = await client.get(f"/app/api/7/xml_cdr?key={DOMAIN_KEY}")
    assert cdr.status_code == 200
    assert cdr.json()["xml_cdr"] == []

    conn = await asyncpg.connect(DSN)
    password = await conn.fetchval("select password from v_extensions where extension_uuid = $1", foreign_uuid)
    await conn.execute("delete from v_extensions where extension_uuid = any($1::uuid[])", [foreign_uuid, own_uuid])
    await conn.close()
    assert password == "foreign-secret"


@pytest.mark.asyncio
async def test_recording_path_cannot_leave_recordings_dir(client, monkeypatch, tmp_path):
    monkeypatch.setenv("FUSIONPBX_API_RECORDINGS_DIR", str(tmp_path))
    from fusionpbx_api.settings import get_settings

    get_settings.cache_clear()
    outside = tmp_path.parent / "outside-secret.txt"
    outside.write_text("secret")
    recording_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/recordings?key={KEY}&domain_uuid={DOMAIN}",
        json={
            "recordings": [
                {
                    "recording_uuid": recording_uuid,
                    "domain_uuid": DOMAIN,
                    "recording_filename": str(outside),
                    "recording_name": "outside",
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    fetched = await client.get(f"/app/api/7/recordings/{recording_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert fetched.status_code == 200
    assert "recording_base64" not in fetched.json()[0] or not fetched.json()[0].get("recording_base64")
    await client.delete(f"/app/api/7/recordings/{recording_uuid}?key={KEY}&domain_uuid={DOMAIN}")
    assert outside.exists()
    outside.unlink()


@pytest.mark.asyncio
async def test_phone_and_call_plugins_stay_in_domain(client, monkeypatch):
    commands: list[str] = []

    def fake_api(self, command, timeout=5.0):
        commands.append(command)
        if command == "show registrations as json":
            return (
                'Content-Type: application/json\n\n'
                '{"rows":[{"sip-auth-user":"1001","sip-auth-realm":"verify.local",'
                '"network-ip":"10.0.0.8","agent":"Yealink SIP-T46G","profile":"internal"}]}'
            )
        if command in {"show calls as json", "show channels as json"}:
            return (
                'Content-Type: application/json\n\n'
                '{"row_count":2,"rows":['
                '{"uuid":"11111111-1111-1111-1111-111111111199","context":"verify.local"},'
                '{"uuid":"22222222-2222-2222-2222-222222222299","context":"other.example"}'
                "]}"
            )
        return "+OK"

    monkeypatch.setattr("fusionpbx_api.esl.EslClient.api", fake_api)
    extension_uuid = str(uuid.uuid4())
    device_uuid = str(uuid.uuid4())
    conn = await asyncpg.connect(DSN)
    await conn.execute(
        """
        insert into v_extensions (extension_uuid, domain_uuid, extension, enabled, user_context)
        values ($1, $2, '1001', true, 'verify.local')
        """,
        extension_uuid,
        DOMAIN,
    )
    await conn.execute(
        """
        insert into v_devices (device_uuid, domain_uuid, device_address, device_vendor, device_enabled)
        values ($1, $2, '001122334455', 'yealink', true)
        """,
        device_uuid,
        DOMAIN,
    )
    await conn.execute(
        """
        insert into v_device_lines (device_line_uuid, device_uuid, domain_uuid, line_number, user_id, enabled)
        values ($1, $2, $3, '1', '1001', true)
        """,
        str(uuid.uuid4()),
        device_uuid,
        DOMAIN,
    )
    await conn.close()

    provision = await client.get(f"/app/api/7/device_provision?key={KEY}&device_uuid={device_uuid}")
    assert provision.status_code == 200, provision.text
    reboot = await client.get(f"/app/api/7/device_reboot?key={KEY}&mac=001122334455")
    assert reboot.status_code == 200, reboot.text
    calls = await client.get(f"/app/api/7/show_calls?key={KEY}&domain_uuid={DOMAIN}")
    assert calls.status_code == 200, calls.text
    uuids = [row["uuid"] for row in calls.json()["rows"]]
    assert "11111111-1111-1111-1111-111111111199" in uuids
    assert "22222222-2222-2222-2222-222222222299" not in uuids
    originated = await client.get(
        f"/app/api/7/originate?key={KEY}&extension=1001&destination=1004&auto_answer=true"
    )
    assert originated.status_code == 200, originated.text
    hung = await client.get(f"/app/api/7/hangup?key={KEY}&uuid=11111111-1111-1111-1111-111111111199")
    assert hung.status_code == 200, hung.text
    foreign = await client.get(f"/app/api/7/hangup?key={KEY}&uuid=22222222-2222-2222-2222-222222222299")
    assert foreign.status_code == 200
    assert any("event_notify internal check_sync 1001@verify.local yealink" in command for command in commands)
    assert any("event_notify internal reboot 1001@verify.local yealink 10.0.0.8" in command for command in commands)
    assert any(command.startswith("originate {sip_auto_answer=true}user/1001@verify.local 1004") for command in commands)

    conn = await asyncpg.connect(DSN)
    await conn.execute("delete from v_device_lines where device_uuid = $1", device_uuid)
    await conn.execute("delete from v_devices where device_uuid = $1", device_uuid)
    await conn.execute("delete from v_extensions where extension_uuid = $1", extension_uuid)
    await conn.close()


@pytest.mark.asyncio
async def test_api_event_webhook_round_trip(client):
    event_uuid = str(uuid.uuid4())
    header_uuid = str(uuid.uuid4())
    created = await client.post(
        f"/app/api/7/api_events?key={KEY}",
        json={
            "api_events": [
                {
                    "api_event_uuid": event_uuid,
                    "domain_uuid": DOMAIN,
                    "api_event_name": "CHANNEL_ANSWER",
                    "api_event_url": "https://hooks.example.com/calls",
                    "api_event_http_auth_username": "hook",
                    "api_event_http_auth_password": "hook-secret",
                    "api_event_enabled": "true",
                    "api_event_headers": [
                        {
                            "api_event_header_uuid": header_uuid,
                            "api_event_uuid": event_uuid,
                            "event_header_key": "X-Hook",
                            "event_header_value": "calls",
                            "event_header_enabled": "true",
                        }
                    ],
                }
            ]
        },
    )
    assert created.status_code == 200, created.text
    assert "api_event_http_auth_password" not in created.json()["api_events"][0]
    listed = await client.get(f"/app/api/7/api_events?key={KEY}")
    assert listed.status_code == 200, listed.text
    row = next(item for item in listed.json()["api_events"] if item["api_event_uuid"] == event_uuid)
    assert row["api_event_url"] == "https://hooks.example.com/calls"
    assert row["api_event_headers"][0]["event_header_key"] == "X-Hook"
    from fusionpbx_api.webhooks.worker import matches

    assert matches(
        {"api_event_name": "CHANNEL_ANSWER", "api_event_url": row["api_event_url"], "domain_name": "verify.local"},
        {"Event-Name": "CHANNEL_ANSWER", "Caller-Context": "verify.local"},
    )
    deleted = await client.delete(f"/app/api/7/api_events/{event_uuid}?key={KEY}")
    assert deleted.status_code == 200
