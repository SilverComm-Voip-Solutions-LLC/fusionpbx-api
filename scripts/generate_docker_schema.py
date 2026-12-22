#!/usr/bin/env python3
"""Build docker/schema.sql from FusionPBX app_config.php table definitions."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = Path("/home/eli/Projects/fusionpbx")
OUT = ROOT / "docker" / "schema.sql"

TABLE_RE = re.compile(
    r"""\['db'\]\[\$y\]\['table'\]\['name'\](?:\['text'\])?\s*=\s*["']([^"']+)["']"""
)
FIELD_NAME_RE = re.compile(
    r"""\['fields'\]\[\$z\]\['name'\](?:\['text'\])?\s*=\s*["']([^"']+)["']"""
)
TYPE_RE = re.compile(
    r"""\['fields'\]\[\$z\]\['type'\](?:\['pgsql'\])?\s*=\s*["']([^"']+)["']"""
)
KEY_RE = re.compile(r"""\['fields'\]\[\$z\]\['key'\]\['type'\]\s*=\s*["']primary["']""")
DEPRECATED_RE = re.compile(r"""\['fields'\]\[\$z\]\['deprecated'\]\s*=\s*["']true["']""")

PG_TYPES = {
    "uuid": "uuid",
    "text": "text",
    "boolean": "boolean",
    "numeric": "numeric",
    "integer": "integer",
    "serial": "integer",
    "bigint": "bigint",
    "smallint": "smallint",
    "timestamptz": "timestamptz",
    "timestamp": "timestamp",
    "date": "date",
    "json": "jsonb",
    "jsonb": "jsonb",
}


def pg_type(raw: str) -> str:
    token = raw.strip().lower()
    if token in PG_TYPES:
        return PG_TYPES[token]
    if token.startswith("char") or token.startswith("varchar"):
        return "text"
    return "text"


def parse_file(path: Path) -> dict[str, list[tuple[str, str, bool]]]:
    tables: dict[str, list[tuple[str, str, bool]]] = {}
    current: str | None = None
    field: str | None = None
    field_type = "text"
    primary = False
    deprecated = False

    def flush() -> None:
        nonlocal field, field_type, primary, deprecated
        if current and field and not deprecated:
            tables.setdefault(current, [])
            if field not in {name for name, _, _ in tables[current]}:
                tables[current].append((field, pg_type(field_type), primary))
        field = None
        field_type = "text"
        primary = False
        deprecated = False

    for line in path.read_text(errors="replace").splitlines():
        table_match = TABLE_RE.search(line)
        if table_match:
            flush()
            current = table_match.group(1)
            tables.setdefault(current, [])
            continue
        name_match = FIELD_NAME_RE.search(line)
        if name_match and current:
            flush()
            field = name_match.group(1)
            continue
        if field is None:
            continue
        type_match = TYPE_RE.search(line)
        if type_match:
            field_type = type_match.group(1)
        if KEY_RE.search(line):
            primary = True
        if DEPRECATED_RE.search(line):
            deprecated = True
    flush()
    return tables


def render(tables: dict[str, list[tuple[str, str, bool]]]) -> str:
    lines = [
        "create extension if not exists pgcrypto;",
        "",
    ]
    for name in sorted(tables):
        fields = tables[name]
        if not fields:
            continue
        cols = []
        pk = None
        for field, typ, primary in fields:
            cols.append(f"  {field} {typ}")
            if primary and pk is None:
                pk = field
        if pk:
            cols.append(f"  primary key ({pk})")
        lines.append(f"create table if not exists {name} (")
        lines.append(",\n".join(cols))
        lines.append(");")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SOURCE
    if not source.is_dir():
        print(f"FusionPBX source not found: {source}", file=sys.stderr)
        return 1
    tables: dict[str, list[tuple[str, str, bool]]] = {}
    for path in sorted(source.glob("**/app_config.php")):
        for name, fields in parse_file(path).items():
            if not name.startswith("v_"):
                continue
            existing = tables.setdefault(name, [])
            seen = {field for field, _, _ in existing}
            for item in fields:
                if item[0] not in seen:
                    existing.append(item)
                    seen.add(item[0])
    OUT.write_text(render(tables))
    print(f"wrote {OUT} ({len(tables)} tables)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
