import secrets
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import asyncpg

from fusionpbx_api.cache import Cache
from fusionpbx_api.db import acquire
from fusionpbx_api.errors import ApiError
from fusionpbx_api.settings import get_settings

BUNDLED_TEMPLATES = Path(__file__).with_name("default_dialplans")
TEMPLATE_GLOB = "*/*/resources/switch/conf/dialplan/*.xml"
DEFAULT_PIN_LENGTH = 8

DIALPLAN_COLUMNS = (
    "dialplan_uuid",
    "domain_uuid",
    "app_uuid",
    "dialplan_context",
    "dialplan_name",
    "dialplan_number",
    "dialplan_destination",
    "dialplan_continue",
    "dialplan_xml",
    "dialplan_order",
    "dialplan_enabled",
    "dialplan_description",
    "insert_date",
)
DETAIL_COLUMNS = (
    "dialplan_detail_uuid",
    "dialplan_uuid",
    "domain_uuid",
    "dialplan_detail_tag",
    "dialplan_detail_type",
    "dialplan_detail_data",
    "dialplan_detail_break",
    "dialplan_detail_inline",
    "dialplan_detail_group",
    "dialplan_detail_order",
    "dialplan_detail_enabled",
    "insert_date",
)


@dataclass(frozen=True)
class DialplanTemplate:
    source: str
    app_uuid: uuid.UUID
    name: str
    context: str
    xml: str


def template_files() -> list[Path]:
    settings = get_settings()
    if settings.dialplan_template_dir:
        directory = Path(settings.dialplan_template_dir)
        files = sorted(directory.glob("*.xml"))
        if not files:
            raise ApiError(503, f"No dialplan templates found in {directory}")
        return files
    installed = sorted(Path(settings.fusionpbx_dir).glob(TEMPLATE_GLOB))
    if installed:
        return installed
    return sorted(BUNDLED_TEMPLATES.glob("*.xml"))


def load_templates() -> list[DialplanTemplate]:
    templates: dict[uuid.UUID, DialplanTemplate] = {}
    for path in template_files():
        try:
            text = path.read_text(encoding="utf-8")
            root = ET.fromstring(text)
        except (OSError, UnicodeDecodeError, ET.ParseError) as exc:
            raise ApiError(503, f"Cannot read dialplan template {path.name}: {exc}") from exc
        if root.tag != "extension" or root.get("global") == "true":
            continue
        try:
            app_uuid = uuid.UUID(root.get("app_uuid", ""))
        except ValueError as exc:
            raise ApiError(503, f"Dialplan template {path.name} has no valid app_uuid") from exc
        templates.setdefault(
            app_uuid,
            DialplanTemplate(
                source=path.name,
                app_uuid=app_uuid,
                name=root.get("name", ""),
                context=root.get("context", "${domain_name}"),
                xml=text,
            ),
        )
    return list(templates.values())


def _flag(value: str | None, default: bool | None) -> bool | None:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"true", "t", "1", "yes"}


def _text(value: str | None) -> str | None:
    return value if value else None


def _attr(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")


def _data(value: str | None) -> str:
    return _attr((value or "").replace("$$", "$"))


def build_dialplan(
    template: DialplanTemplate,
    domain_uuid: uuid.UUID,
    domain_name: str,
    now: datetime,
    pin_length: int = DEFAULT_PIN_LENGTH,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    pin = "".join(secrets.choice("0123456789") for _ in range(pin_length))
    text = template.xml.replace("{v_context}", _attr(domain_name)).replace("{v_pin_number}", pin)
    root = ET.fromstring(text)
    dialplan_uuid = uuid.uuid4()
    name = root.get("name", "")
    context = root.get("context", "${domain_name}").replace("${domain_name}", domain_name)
    continues = _flag(root.get("continue"), None)

    details: list[dict[str, Any]] = []
    lines = [
        (
            f'<extension name="{_attr(name)}" continue="{"true" if continues else "false"}" '
            f'uuid="{dialplan_uuid}">'
        )
    ]
    group = 0
    order = 5

    def add(tag: str, kind: str | None, data: str | None, element: ET.Element) -> None:
        details.append(
            {
                "dialplan_detail_uuid": uuid.uuid4(),
                "dialplan_uuid": dialplan_uuid,
                "domain_uuid": domain_uuid,
                "dialplan_detail_tag": tag,
                "dialplan_detail_type": _text(kind),
                "dialplan_detail_data": _text(data),
                "dialplan_detail_break": _text(element.get("break"))
                if tag == "condition"
                else None,
                "dialplan_detail_inline": _text(element.get("inline"))
                if tag != "condition"
                else None,
                "dialplan_detail_group": group,
                "dialplan_detail_order": order,
                "dialplan_detail_enabled": _flag(element.get("enabled"), True),
                "insert_date": now,
            }
        )

    for condition in root.findall("condition"):
        field = condition.get("field")
        expression = condition.get("expression")
        add("condition", field, expression, condition)
        condition_on = details[-1]["dialplan_detail_enabled"]
        brk = condition.get("break")
        head = f'\t<condition field="{_attr(field)}" expression="{_data(expression)}"'
        if brk:
            head += f' break="{_attr(brk)}"'

        actions = condition.findall("action") + condition.findall("anti-action")
        body: list[str] = []
        if actions:
            order += 5
            for action in actions:
                application = action.get("application")
                data = action.get("data")
                add(action.tag, application, data, action)
                if details[-1]["dialplan_detail_enabled"]:
                    inline = action.get("inline")
                    suffix = f' inline="{_attr(inline)}"' if inline else ""
                    body.append(
                        f'\t\t<{action.tag} application="{_attr(application)}" '
                        f'data="{_data(data)}"{suffix}/>'
                    )
                order += 5
            group += 1
        order += 5

        if condition_on:
            if body:
                lines.extend([head + ">", *body, "\t</condition>"])
            else:
                lines.append(head + "/>")
    lines.append("</extension>")

    order_value = root.get("order")
    dialplan = {
        "dialplan_uuid": dialplan_uuid,
        "domain_uuid": domain_uuid,
        "app_uuid": template.app_uuid,
        "dialplan_context": context,
        "dialplan_name": name,
        "dialplan_number": _text(root.get("number")),
        "dialplan_destination": _flag(root.get("destination"), None),
        "dialplan_continue": continues,
        "dialplan_xml": "\n".join(lines),
        "dialplan_order": Decimal(order_value) if order_value else None,
        "dialplan_enabled": _flag(root.get("enabled"), True),
        "dialplan_description": _text(root.get("description")),
        "insert_date": now,
    }
    return dialplan, details


def db_value(value: Any, data_type: str) -> Any:
    """Convert a value to the Python type asyncpg expects for this column."""
    if value is None:
        return None
    if data_type.startswith("timestamp"):
        return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    if data_type == "uuid":
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    if data_type == "boolean":
        return value if isinstance(value, bool) else _flag(str(value), None)
    if data_type == "numeric":
        return value if isinstance(value, Decimal) else Decimal(str(value))
    if data_type in {"integer", "bigint", "smallint"}:
        return int(value)
    if data_type in {"double precision", "real"}:
        return float(value)
    if data_type in {"text", "character varying", "character"}:
        if isinstance(value, bool):
            return "true" if value else "false"
        return value if isinstance(value, str) else str(value)
    return value


async def _insert_rows(
    conn: asyncpg.Connection,
    table: str,
    columns: tuple[str, ...],
    rows: list[dict[str, Any]],
) -> None:
    if not rows:
        return
    types = {
        row["column_name"]: row["data_type"]
        for row in await conn.fetch(
            """
            select column_name, data_type from information_schema.columns
            where table_schema = 'public' and table_name = $1
            """,
            table,
        )
    }
    present = [column for column in columns if column in types]
    placeholders = ", ".join(f"${i}" for i in range(1, len(present) + 1))
    await conn.executemany(
        f"insert into {table} ({', '.join(present)}) values ({placeholders})",
        [tuple(db_value(row[column], types[column]) for column in present) for row in rows],
    )


async def _pin_length(conn: asyncpg.Connection) -> int:
    value = await conn.fetchval(
        """
        select default_setting_value from v_default_settings
        where default_setting_category = 'security'
          and default_setting_subcategory = 'pin_length'
          and default_setting_enabled::text in ('true', 't', '1')
        limit 1
        """
    )
    try:
        length = int(value)
    except (TypeError, ValueError):
        return DEFAULT_PIN_LENGTH
    return length if length > 0 else DEFAULT_PIN_LENGTH


async def seed_domain_dialplans(
    domain_uuid: str, templates: list[DialplanTemplate] | None = None
) -> None:
    async with acquire() as conn, conn.transaction():
        domain = await conn.fetchrow(
            "select domain_uuid, domain_name from v_domains where domain_uuid = $1",
            domain_uuid,
        )
        if domain is None:
            raise ApiError(404, "Domain not found")
        target = uuid.UUID(str(domain["domain_uuid"]))
        domain_name = domain["domain_name"]
        await conn.execute(
            "select pg_advisory_xact_lock(hashtextextended($1, 0))",
            f"seed_domain_dialplans:{target}",
        )
        if templates is None:
            templates = load_templates()
        existing = await conn.fetch(
            """
                select domain_uuid, app_uuid, dialplan_name, dialplan_context from v_dialplans
                where domain_uuid = $1 or domain_uuid is null
                """,
            domain["domain_uuid"],
        )
        apps = {str(row["app_uuid"]) for row in existing if row["app_uuid"]}
        named = {
            (row["dialplan_name"], row["dialplan_context"])
            for row in existing
            if row["domain_uuid"] is not None
        }
        missing = [
            template
            for template in templates
            if str(template.app_uuid) not in apps
            and (
                template.name.replace("{v_context}", domain_name),
                template.context.replace("{v_context}", domain_name).replace(
                    "${domain_name}", domain_name
                ),
            )
            not in named
        ]
        if not missing:
            return
        now = datetime.now(UTC)
        pin_length = await _pin_length(conn)
        dialplans: list[dict[str, Any]] = []
        details: list[dict[str, Any]] = []
        for template in missing:
            dialplan, rows = build_dialplan(template, target, domain_name, now, pin_length)
            dialplans.append(dialplan)
            details.extend(rows)
        await _insert_rows(conn, "v_dialplans", DIALPLAN_COLUMNS, dialplans)
        await _insert_rows(conn, "v_dialplan_details", DETAIL_COLUMNS, details)

    cache = Cache()
    for context in sorted({domain_name, *(row["dialplan_context"] for row in dialplans)}):
        cache.delete(f"dialplan:{context}")
