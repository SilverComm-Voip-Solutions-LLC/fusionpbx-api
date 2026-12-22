import os
import uuid
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient

from fusionpbx_api.main import app
from test_api import seed_domain_user

DSN = os.environ.get(
    "FUSIONPBX_API_DATABASE_DSN", "postgresql://fusionpbx:fusionpbx@127.0.0.1:55432/fusionpbx"
)
KEY = "verify-api-key-32-characters-ok"
DOMAIN = "11111111-1111-1111-1111-111111111111"
SUPERADMIN_USER = "22222222-2222-2222-2222-222222222222"
VIEWER_USER = "dddddddd-0000-0000-0000-000000000001"
VIEWER_GROUP = "message-viewer-group"
VIEWER_KEY = "message-viewer-key-32-characters"
SENDER_USER = "dddddddd-0000-0000-0000-000000000002"
SENDER_GROUP = "message-sender-group"
SENDER_KEY = "message-sender-key-32-characters"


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


def unique_number() -> str:
    return f"1555{uuid.uuid4().int % 10**7:07d}"


class Seeder:
    def __init__(self, conn: asyncpg.Connection):
        self.conn = conn
        self.destinations: list[str] = []
        self.numbers: list[str] = []
        self.messages: list[str] = []
        self.domains: list[str] = []
        self.users: list[tuple[str, str]] = []

    async def destination(
        self, number: str, domain_uuid: str = DOMAIN, provider_uuid: str | None = None
    ) -> str:
        provider_uuid = provider_uuid or str(uuid.uuid4())
        destination_uuid = str(uuid.uuid4())
        await self.conn.execute(
            """
            insert into v_destinations (
              destination_uuid, domain_uuid, provider_uuid, destination_type,
              destination_number, destination_context, destination_enabled
            ) values ($1, $2, $3, 'inbound', $4, 'public', true)
            """,
            destination_uuid,
            domain_uuid,
            provider_uuid,
            number,
        )
        self.destinations.append(destination_uuid)
        self.numbers.append(number)
        return provider_uuid

    async def inbound(
        self,
        *,
        domain_uuid: str = DOMAIN,
        stamp: datetime | None = None,
        text: str = "Inbound hello",
    ) -> str:
        message_uuid = str(uuid.uuid4())
        await self.conn.execute(
            """
            insert into v_messages (
              message_uuid, domain_uuid, message_type, message_direction,
              message_from, message_to, message_text, message_date, insert_date
            ) values (
              $1, $2, 'sms', 'inbound',
              $3, $4, $5, coalesce($6::timestamptz, now()), coalesce($6::timestamptz, now())
            )
            """,
            message_uuid,
            domain_uuid,
            unique_number(),
            unique_number(),
            text,
            stamp,
        )
        self.messages.append(message_uuid)
        return message_uuid

    async def domain(self, domain_uuid: str | None = None) -> str:
        domain_uuid = domain_uuid or str(uuid.uuid4())
        await self.conn.execute(
            "insert into v_domains (domain_uuid, domain_name, domain_enabled) values ($1, $2, true)",
            domain_uuid,
            f"messages-{domain_uuid[:8]}.example",
        )
        self.domains.append(domain_uuid)
        return domain_uuid

    async def domain_user(
        self, *, user_uuid: str, username: str, key: str, group_name: str, permissions: list[str]
    ) -> None:
        await seed_domain_user(
            self.conn,
            user_uuid=user_uuid,
            domain_uuid=DOMAIN,
            username=username,
            key=key,
            group_name=group_name,
            permissions=permissions,
            group_level=10,
        )
        self.users.append((user_uuid, group_name))

    async def queued(self, number: str) -> list[asyncpg.Record]:
        return await self.conn.fetch(
            "select * from v_message_queue where message_from = $1", number
        )

    async def cleanup(self) -> None:
        await self.conn.execute(
            "delete from v_message_queue where message_from = any($1::text[])", self.numbers
        )
        await self.conn.execute(
            "delete from v_destinations where destination_uuid = any($1::uuid[])", self.destinations
        )
        await self.conn.execute(
            "delete from v_messages where message_uuid = any($1::uuid[])", self.messages
        )
        for user_uuid, group_name in self.users:
            await self.conn.execute(
                "delete from v_group_permissions where group_name = $1", group_name
            )
            await self.conn.execute("delete from v_user_groups where user_uuid = $1", user_uuid)
            await self.conn.execute("delete from v_users where user_uuid = $1", user_uuid)
            await self.conn.execute("delete from v_groups where group_uuid = $1", user_uuid)
        await self.conn.execute(
            "delete from v_domains where domain_uuid = any($1::uuid[])", self.domains
        )


@pytest.fixture
async def seed(client):
    conn = await asyncpg.connect(DSN)
    seeder = Seeder(conn)
    try:
        yield seeder
    finally:
        await seeder.cleanup()
        await conn.close()


@pytest.mark.asyncio
async def test_message_send_requires_key(client):
    response = await client.get(
        "/app/api/7/message_send?message_from=15551212001&message_to=15559876001&message_text=Hello"
    )
    assert response.status_code == 401
    assert response.json()["code"] == "401"


@pytest.mark.asyncio
async def test_superadmin_queues_outbound_sms(client, seed):
    number = unique_number()
    provider_uuid = await seed.destination(number)
    response = await client.get(
        f"/app/api/7/message_send?key={KEY}&message_from={number}&message_to=15559876001&message_text=Hello"
    )
    assert response.status_code == 200, response.text
    body = response.json()[0]
    assert body["name"] == "message_send"
    assert body["message_status"] == "waiting"
    assert body["message_direction"] == "outbound"
    assert body["message_queue_uuid"]

    rows = await seed.queued(number)
    assert len(rows) == 1
    row = rows[0]
    assert str(row["message_queue_uuid"]) == body["message_queue_uuid"]
    assert row["message_text"] == "Hello"
    assert row["message_from"] == number
    assert row["message_to"] == "15559876001"
    assert row["message_type"] == "sms"
    assert row["message_status"] == "waiting"
    assert row["message_direction"] == "outbound"
    assert row["hostname"]
    assert str(row["domain_uuid"]) == DOMAIN
    assert str(row["provider_uuid"]) == provider_uuid
    assert str(row["user_uuid"]) == SUPERADMIN_USER


@pytest.mark.asyncio
async def test_message_send_accepts_short_parameter_names(client, seed):
    number = unique_number()
    await seed.destination(number)
    response = await client.get(
        f"/app/api/7/message_send?key={KEY}&from={number}&to=15559876001&text=Short"
    )
    assert response.status_code == 200, response.text
    rows = await seed.queued(number)
    assert len(rows) == 1
    assert str(rows[0]["message_queue_uuid"]) == response.json()[0]["message_queue_uuid"]
    assert rows[0]["message_to"] == "15559876001"
    assert rows[0]["message_text"] == "Short"


@pytest.mark.asyncio
async def test_message_send_rejects_bad_input(client, seed):
    number = unique_number()
    await seed.destination(number)
    missing_text = await client.get(
        f"/app/api/7/message_send?key={KEY}&message_from={number}&message_to=15559876001"
    )
    assert missing_text.status_code == 400, missing_text.text
    bad_to = await client.get(
        f"/app/api/7/message_send?key={KEY}&message_from={number}&message_to=not-a-number&message_text=Hello"
    )
    assert bad_to.status_code == 400, bad_to.text
    assert await seed.queued(number) == []


@pytest.mark.asyncio
async def test_message_send_without_destination_is_not_found(client, seed):
    number = unique_number()
    seed.numbers.append(number)
    response = await client.get(
        f"/app/api/7/message_send?key={KEY}&message_from={number}&message_to=15559876001&message_text=Hello"
    )
    assert response.status_code == 404, response.text
    assert await seed.queued(number) == []


@pytest.mark.asyncio
async def test_lists_inbound_messages(client, seed):
    message_uuid = await seed.inbound(text="Inbound for superadmin")
    response = await client.get(f"/app/api/7/messages?key={KEY}&message_direction=inbound")
    assert response.status_code == 200, response.text
    rows = response.json()["messages"]
    row = next(item for item in rows if item["message_uuid"] == message_uuid)
    assert row["message_direction"] == "inbound"
    assert row["message_text"] == "Inbound for superadmin"
    assert all(item["message_direction"] == "inbound" for item in rows)


@pytest.mark.asyncio
async def test_view_only_domain_key_cannot_send(client, seed):
    await seed.domain_user(
        user_uuid=VIEWER_USER,
        username="message-viewer",
        key=VIEWER_KEY,
        group_name=VIEWER_GROUP,
        permissions=["message_view"],
    )
    own_number = unique_number()
    await seed.destination(own_number)
    foreign_domain = await seed.domain()
    foreign_number = unique_number()
    await seed.destination(foreign_number, domain_uuid=foreign_domain)
    own_message = await seed.inbound(text="Inbound for viewer")
    foreign_message = await seed.inbound(
        domain_uuid=foreign_domain, text="Inbound for foreign domain"
    )

    sent = await client.get(
        f"/app/api/7/message_send?key={VIEWER_KEY}&message_from={own_number}&message_to=15559876001&message_text=Hello"
    )
    assert sent.status_code == 403, sent.text
    foreign = await client.get(
        f"/app/api/7/message_send?key={VIEWER_KEY}&message_from={foreign_number}&message_to=15559876001&message_text=Hello"
    )
    assert foreign.status_code == 403, foreign.text
    assert await seed.queued(own_number) == []
    assert await seed.queued(foreign_number) == []

    listed = await client.get(f"/app/api/7/messages?key={VIEWER_KEY}&message_direction=inbound")
    assert listed.status_code == 200, listed.text
    uuids = {row["message_uuid"] for row in listed.json()["messages"]}
    assert own_message in uuids
    assert foreign_message not in uuids


@pytest.mark.asyncio
async def test_domain_sender_cannot_queue_foreign_destination(client, seed):
    await seed.domain_user(
        user_uuid=SENDER_USER,
        username="message-sender",
        key=SENDER_KEY,
        group_name=SENDER_GROUP,
        permissions=["message_view", "message_add"],
    )
    own_number = unique_number()
    await seed.destination(own_number)
    foreign_domain = await seed.domain()
    foreign_number = unique_number()
    await seed.destination(foreign_number, domain_uuid=foreign_domain)

    own = await client.get(
        f"/app/api/7/message_send?key={SENDER_KEY}&message_from={own_number}&message_to=15559876001&message_text=Hello"
    )
    assert own.status_code == 200, own.text
    queued = await seed.queued(own_number)
    assert len(queued) == 1
    assert str(queued[0]["user_uuid"]) == SENDER_USER

    foreign = await client.get(
        f"/app/api/7/message_send?key={SENDER_KEY}&message_from={foreign_number}&message_to=15559876001&message_text=Hello"
    )
    assert foreign.status_code == 404, foreign.text
    targeted = await client.get(
        f"/app/api/7/message_send?key={SENDER_KEY}&domain_uuid={foreign_domain}"
        f"&message_from={foreign_number}&message_to=15559876001&message_text=Hello"
    )
    assert targeted.status_code == 403, targeted.text
    assert await seed.queued(foreign_number) == []


@pytest.mark.asyncio
async def test_domain_sender_prefers_own_domain_for_shared_number(client, seed):
    await seed.domain_user(
        user_uuid=SENDER_USER,
        username="message-sender",
        key=SENDER_KEY,
        group_name=SENDER_GROUP,
        permissions=["message_add"],
    )
    # Inserted first and sorting before DOMAIN, so a lookup that ignored the target domain would find it first.
    foreign_domain = await seed.domain(str(uuid.UUID(int=uuid.uuid4().int >> 8)))
    number = unique_number()
    await seed.destination(number, domain_uuid=foreign_domain)
    own_provider = await seed.destination(number)

    response = await client.get(
        f"/app/api/7/message_send?key={SENDER_KEY}&message_from={number}&message_to=15559876001&message_text=Hello"
    )
    assert response.status_code == 200, response.text
    assert response.json()[0]["domain_uuid"] == DOMAIN
    queued = await seed.queued(number)
    assert len(queued) == 1
    assert str(queued[0]["domain_uuid"]) == DOMAIN
    assert str(queued[0]["provider_uuid"]) == own_provider
    assert str(queued[0]["user_uuid"]) == SENDER_USER


@pytest.mark.asyncio
@pytest.mark.parametrize("domain_uuid", ["not-a-uuid", "all"])
async def test_superadmin_send_rejects_invalid_domain_uuid(client, seed, domain_uuid):
    number = unique_number()
    await seed.destination(number)
    response = await client.get(
        f"/app/api/7/message_send?key={KEY}&domain_uuid={domain_uuid}"
        f"&message_from={number}&message_to=15559876001&message_text=Hello"
    )
    assert response.status_code == 400, response.text
    assert response.json() == {"code": "400", "message": "Invalid domain_uuid"}
    assert await seed.queued(number) == []


@pytest.mark.asyncio
async def test_superadmin_sends_from_foreign_number_only_with_domain_uuid(client, seed):
    foreign_domain = await seed.domain()
    number = unique_number()
    provider_uuid = await seed.destination(number, domain_uuid=foreign_domain)
    query = f"key={KEY}&message_from={number}&message_to=15559876001&message_text=Hello"

    untargeted = await client.get(f"/app/api/7/message_send?{query}")
    assert untargeted.status_code == 404, untargeted.text
    assert await seed.queued(number) == []

    targeted = await client.get(f"/app/api/7/message_send?{query}&domain_uuid={foreign_domain}")
    assert targeted.status_code == 200, targeted.text
    assert targeted.json()[0]["domain_uuid"] == foreign_domain
    queued = await seed.queued(number)
    assert len(queued) == 1
    assert str(queued[0]["domain_uuid"]) == foreign_domain
    assert str(queued[0]["provider_uuid"]) == provider_uuid
    assert str(queued[0]["user_uuid"]) == SUPERADMIN_USER


SUBSCRIPTION = {
    "api_event_name": "CUSTOM",
    "api_event_subclass": "messages::inbound",
    "api_event_url": "https://hooks.example.com/sms",
    "domain_name": "verify.local",
}


@pytest.fixture
def delivered(monkeypatch):
    from fusionpbx_api.webhooks import worker

    found: list[tuple[list, dict[str, str]]] = []

    async def capture(subscriptions, fields):
        found.append((subscriptions, fields))

    monkeypatch.setattr(worker, "deliver", capture)
    return found


def test_inbound_event_matches_message_subscription():
    from fusionpbx_api.messages import inbound_event
    from fusionpbx_api.webhooks.worker import matches

    message_uuid = str(uuid.uuid4())
    fields = inbound_event(
        {
            "message_uuid": message_uuid,
            "domain_uuid": DOMAIN,
            "domain_name": "verify.local",
            "message_type": "sms",
            "message_direction": "inbound",
            "message_from": "15559876001",
            "message_to": "15551212001",
            "message_text": "Hello inbound",
            "provider_uuid": None,
        }
    )
    assert fields["Event-Name"] == "CUSTOM"
    assert fields["Event-Subclass"] == "messages::inbound"
    assert fields["message_text"] == "Hello inbound"
    assert fields["domain_name"] == "verify.local"
    assert fields["message_uuid"] == message_uuid
    assert fields["provider_uuid"] == ""

    assert matches(SUBSCRIPTION, fields)
    assert not matches({**SUBSCRIPTION, "api_event_subclass": "messages::outbound"}, fields)
    assert not matches({**SUBSCRIPTION, "domain_name": "other.example"}, fields)
    assert not matches({**SUBSCRIPTION, "api_event_url": ""}, fields)


@pytest.mark.asyncio
async def test_poll_inbound_messages_delivers_only_new_rows(client, seed, delivered):
    from fusionpbx_api.webhooks import worker

    subscriptions = [SUBSCRIPTION]
    now = datetime.now(UTC)
    await seed.inbound(stamp=now - timedelta(minutes=1), text="Historical")

    cursor = await worker.poll_inbound_messages(subscriptions, None)
    assert cursor is not None
    assert delivered == []

    new_uuid = await seed.inbound(stamp=now, text="Fresh inbound")
    advanced = await worker.poll_inbound_messages(subscriptions, cursor)
    assert advanced is not None
    assert advanced[1] == new_uuid
    assert advanced[0] == now
    assert len(delivered) == 1
    passed, fields = delivered[0]
    assert passed is subscriptions
    assert fields["message_uuid"] == new_uuid
    assert fields["Event-Subclass"] == "messages::inbound"
    assert fields["message_text"] == "Fresh inbound"
    assert fields["domain_name"] == "verify.local"
    assert worker.matches(subscriptions[0], fields)

    again = await worker.poll_inbound_messages(subscriptions, advanced)
    assert again == advanced
    assert len(delivered) == 1


@pytest.mark.asyncio
async def test_poll_from_empty_table_delivers_first_inbound(client, seed, delivered):
    from fusionpbx_api.webhooks import worker

    existing = await seed.conn.fetchval(
        "select count(*) from v_messages where message_direction = 'inbound'"
    )
    if existing:
        pytest.skip("v_messages already holds inbound rows; the empty-start cursor needs none")
    subscriptions = [SUBSCRIPTION]

    cursor = await worker.poll_inbound_messages(subscriptions, None)
    assert cursor is not None
    assert cursor[1] == "00000000-0000-0000-0000-000000000000"
    assert delivered == []

    message_uuid = await seed.inbound(text="First inbound")
    advanced = await worker.poll_inbound_messages(subscriptions, cursor)
    assert advanced is not None
    assert advanced[1] == message_uuid
    assert len(delivered) == 1
    assert delivered[0][1]["message_uuid"] == message_uuid
    assert delivered[0][1]["message_text"] == "First inbound"
