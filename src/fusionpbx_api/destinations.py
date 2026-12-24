import re
from typing import Any

from fusionpbx_api.db import acquire
from fusionpbx_api.errors import ApiError

TIME_CONDITION_APP = "4b821450-926b-175a-af93-a03c441818b1"
SELECT_TYPES = frozenset({"dialplan", "ivr"})
GROUP_LABELS = {
    "extensions": "Extensions",
    "call_groups": "Call Groups",
    "voicemails": "Voicemails",
    "ivr_menus": "IVR Menus",
    "ivr_menus_sub": "IVR Submenus",
    "ivr_menus_other": "IVR Menu Actions",
    "ring_groups": "Ring Groups",
    "call_flows": "Call Flows",
    "time_conditions": "Time Conditions",
    "call_centers": "Call Centers",
    "conferences": "Conferences",
    "conference_centers": "Conference Centers",
    "fax": "Fax",
    "fifo": "FIFO",
    "recordings": "Recordings",
    "playback": "Playback",
    "phrases": "Phrases",
    "bridges": "Bridges",
    "destinations": "Destinations",
    "dialplans": "Dialplans",
    "tones": "Tones",
    "other": "Other",
}
GROUP_ORDER = tuple(GROUP_LABELS)
LEGACY_QUERIES = {
    "extension": "select extension as destination, effective_caller_id_name as name from v_extensions where domain_uuid = $1 and enabled = true",
    "ivr": "select ivr_menu_extension as destination, ivr_menu_name as name from v_ivr_menus where domain_uuid = $1 and ivr_menu_enabled = true",
    "ring_group": "select ring_group_extension as destination, ring_group_name as name from v_ring_groups where domain_uuid = $1 and ring_group_enabled = true",
    "call_flow": "select call_flow_extension as destination, call_flow_name as name from v_call_flows where domain_uuid = $1 and call_flow_enabled = true",
    "conference": "select conference_extension as destination, conference_name as name from v_conferences where domain_uuid = $1 and conference_enabled = true",
}


def natural_key(value: str | None) -> list[Any]:
    parts = re.split(r"(\d+)", value or "")
    return [int(part) if part.isdigit() else part.lower() for part in parts]


def join_label(*parts: Any) -> str:
    return " ".join(str(part).strip() for part in parts if part not in (None, "") and str(part).strip())


def context_for(value: Any, domain_name: str) -> str:
    text = str(value).strip() if value not in (None, "") else ""
    return text or domain_name


def transfer_action(select: str, destination: str, context: str) -> str:
    if select == "ivr":
        return f"menu-exec-app:transfer {destination} XML {context}"
    return f"transfer:{destination} XML {context}"


def app_action(select: str, application: str, data: str) -> str:
    if select == "ivr":
        return f"menu-exec-app:{application} {data}".rstrip()
    return f"{application}:{data}"


def item(
    *,
    uuid: Any = None,
    name: Any = None,
    extension: Any = None,
    label: str,
    action: str,
) -> dict[str, Any]:
    return {
        "uuid": str(uuid) if uuid else None,
        "name": str(name) if name not in (None, "") else None,
        "extension": str(extension) if extension not in (None, "") else None,
        "label": label,
        "action": action,
    }


async def table_exists(conn: Any, table: str) -> bool:
    return bool(await conn.fetchval("select to_regclass($1)", f"public.{table}"))


async def fetch_if_present(conn: Any, table: str, sql: str, *args: Any) -> list[Any]:
    if not await table_exists(conn, table):
        return []
    return list(await conn.fetch(sql, *args))


async def legacy_destinations(conn: Any, domain_uuid: str, kind: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for label, sql in LEGACY_QUERIES.items():
        if kind == "ivr" and label != "ivr":
            continue
        if kind == "dialplan" and label == "ivr":
            continue
        for row in await conn.fetch(sql, domain_uuid):
            found.append({"type": label, "destination": row["destination"], "name": row["name"]})
    return found


def add_unique(items: list[dict[str, Any]], row: dict[str, Any]) -> None:
    if any(existing["action"] == row["action"] for existing in items):
        return
    items.append(row)


async def catalog_groups(
    conn: Any,
    domain_uuid: str,
    domain_name: str,
    select: str,
    group: str | None,
) -> list[dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = {name: [] for name in GROUP_ORDER}

    for row in await fetch_if_present(
        conn,
        "v_extensions",
        """
        select extension_uuid, extension, number_alias, description, user_context, call_group
        from v_extensions
        where domain_uuid = $1 and enabled = true
        """,
        domain_uuid,
    ):
        destination = row["number_alias"] or row["extension"]
        if destination:
            context = context_for(row["user_context"], domain_name)
            add_unique(
                buckets["extensions"],
                item(
                    uuid=row["extension_uuid"],
                    name=row["description"],
                    extension=destination,
                    label=join_label(destination, row["description"]),
                    action=transfer_action(select, str(destination), context),
                ),
            )
        for group_name in str(row["call_group"] or "").split(","):
            group_name = group_name.strip()
            if not group_name:
                continue
            add_unique(
                buckets["call_groups"],
                item(
                    name=group_name,
                    extension=group_name,
                    label=group_name,
                    action=app_action(select, "bridge", f"group/{group_name}@{domain_name}"),
                ),
            )

    for row in await fetch_if_present(
        conn,
        "v_voicemails",
        """
        select voicemail_uuid, voicemail_id, voicemail_description
        from v_voicemails
        where domain_uuid = $1 and voicemail_enabled = true
        """,
        domain_uuid,
    ):
        mailbox = row["voicemail_id"]
        if not mailbox:
            continue
        add_unique(
            buckets["voicemails"],
            item(
                uuid=row["voicemail_uuid"],
                name=row["voicemail_description"],
                extension=mailbox,
                label=join_label(mailbox, row["voicemail_description"]),
                action=transfer_action(select, f"*99{mailbox}", domain_name),
            ),
        )

    for row in await fetch_if_present(
        conn,
        "v_ivr_menus",
        """
        select ivr_menu_uuid, ivr_menu_name, ivr_menu_extension, ivr_menu_context
        from v_ivr_menus
        where domain_uuid = $1 and ivr_menu_enabled = true
        """,
        domain_uuid,
    ):
        extension = row["ivr_menu_extension"]
        if not extension:
            continue
        context = context_for(row["ivr_menu_context"], domain_name)
        add_unique(
            buckets["ivr_menus"],
            item(
                uuid=row["ivr_menu_uuid"],
                name=row["ivr_menu_name"],
                extension=extension,
                label=join_label(extension, row["ivr_menu_name"]),
                action=transfer_action(select, str(extension), context),
            ),
        )
        if select == "ivr":
            add_unique(
                buckets["ivr_menus_sub"],
                item(
                    uuid=row["ivr_menu_uuid"],
                    name=row["ivr_menu_name"],
                    extension=extension,
                    label=join_label(extension, row["ivr_menu_name"]),
                    action=f"menu-sub:{row['ivr_menu_uuid']}",
                ),
            )

    if select == "ivr":
        for name in ("top", "back", "exit"):
            add_unique(
                buckets["ivr_menus_other"],
                item(name=name, label=name, action=f"menu-{name}:"),
            )

    for row in await fetch_if_present(
        conn,
        "v_ring_groups",
        """
        select ring_group_uuid, ring_group_name, ring_group_extension, ring_group_context, ring_group_description
        from v_ring_groups
        where domain_uuid = $1 and ring_group_enabled = true
        """,
        domain_uuid,
    ):
        extension = row["ring_group_extension"]
        if not extension:
            continue
        context = context_for(row["ring_group_context"], domain_name)
        add_unique(
            buckets["ring_groups"],
            item(
                uuid=row["ring_group_uuid"],
                name=row["ring_group_name"],
                extension=extension,
                label=join_label(extension, row["ring_group_name"], row["ring_group_description"]),
                action=transfer_action(select, str(extension), context),
            ),
        )

    for row in await fetch_if_present(
        conn,
        "v_call_flows",
        """
        select call_flow_uuid, call_flow_name, call_flow_extension, call_flow_feature_code, call_flow_context
        from v_call_flows
        where domain_uuid = $1 and call_flow_enabled = true
        """,
        domain_uuid,
    ):
        context = context_for(row["call_flow_context"], domain_name)
        for destination in (row["call_flow_extension"], row["call_flow_feature_code"]):
            if not destination:
                continue
            add_unique(
                buckets["call_flows"],
                item(
                    uuid=row["call_flow_uuid"],
                    name=row["call_flow_name"],
                    extension=destination,
                    label=join_label(destination, row["call_flow_name"]),
                    action=transfer_action(select, str(destination), context),
                ),
            )

    for row in await fetch_if_present(
        conn,
        "v_dialplans",
        """
        select dialplan_uuid, dialplan_name, dialplan_number, dialplan_context, dialplan_description
        from v_dialplans
        where (domain_uuid = $1 or domain_uuid is null)
          and app_uuid::text = $2
          and dialplan_enabled = true
        """,
        domain_uuid,
        TIME_CONDITION_APP,
    ):
        number = row["dialplan_number"]
        if not number:
            continue
        context = context_for(row["dialplan_context"], domain_name)
        add_unique(
            buckets["time_conditions"],
            item(
                uuid=row["dialplan_uuid"],
                name=row["dialplan_name"],
                extension=number,
                label=join_label(number, row["dialplan_name"], row["dialplan_description"]),
                action=transfer_action(select, str(number), context),
            ),
        )

    for row in await fetch_if_present(
        conn,
        "v_call_center_queues",
        """
        select call_center_queue_uuid, queue_name, queue_extension, queue_context, queue_description
        from v_call_center_queues
        where domain_uuid = $1
        """,
        domain_uuid,
    ):
        extension = row["queue_extension"]
        if not extension:
            continue
        context = context_for(row["queue_context"], domain_name)
        add_unique(
            buckets["call_centers"],
            item(
                uuid=row["call_center_queue_uuid"],
                name=row["queue_name"],
                extension=extension,
                label=join_label(extension, row["queue_name"], row["queue_description"]),
                action=transfer_action(select, str(extension), context),
            ),
        )

    for row in await fetch_if_present(
        conn,
        "v_conferences",
        """
        select conference_uuid, conference_name, conference_extension, conference_context, conference_description
        from v_conferences
        where domain_uuid = $1 and conference_enabled = true
        """,
        domain_uuid,
    ):
        extension = row["conference_extension"]
        if not extension:
            continue
        context = context_for(row["conference_context"], domain_name)
        add_unique(
            buckets["conferences"],
            item(
                uuid=row["conference_uuid"],
                name=row["conference_name"],
                extension=extension,
                label=join_label(extension, row["conference_name"], row["conference_description"]),
                action=transfer_action(select, str(extension), context),
            ),
        )

    for row in await fetch_if_present(
        conn,
        "v_conference_centers",
        """
        select conference_center_uuid, conference_center_name, conference_center_extension, conference_center_description
        from v_conference_centers
        where domain_uuid = $1 and conference_center_enabled = true
        """,
        domain_uuid,
    ):
        extension = row["conference_center_extension"]
        if not extension:
            continue
        add_unique(
            buckets["conference_centers"],
            item(
                uuid=row["conference_center_uuid"],
                name=row["conference_center_name"],
                extension=extension,
                label=join_label(extension, row["conference_center_name"], row["conference_center_description"]),
                action=transfer_action(select, str(extension), domain_name),
            ),
        )

    for row in await fetch_if_present(
        conn,
        "v_fax",
        """
        select fax_uuid, fax_name, fax_extension
        from v_fax
        where domain_uuid = $1
        """,
        domain_uuid,
    ):
        extension = row["fax_extension"]
        if not extension:
            continue
        add_unique(
            buckets["fax"],
            item(
                uuid=row["fax_uuid"],
                name=row["fax_name"],
                extension=extension,
                label=join_label(extension, row["fax_name"]),
                action=transfer_action(select, str(extension), domain_name),
            ),
        )

    for row in await fetch_if_present(
        conn,
        "v_fifo",
        """
        select fifo_uuid, fifo_name, fifo_extension
        from v_fifo
        where domain_uuid = $1 and fifo_enabled = true
        """,
        domain_uuid,
    ):
        extension = row["fifo_extension"]
        if not extension:
            continue
        add_unique(
            buckets["fifo"],
            item(
                uuid=row["fifo_uuid"],
                name=row["fifo_name"],
                extension=extension,
                label=join_label(extension, row["fifo_name"]),
                action=transfer_action(select, str(extension), domain_name),
            ),
        )

    recording_path = None
    if await table_exists(conn, "v_default_settings"):
        recording_path = await conn.fetchval(
            """
            select default_setting_value
            from v_default_settings
            where default_setting_category = 'switch'
              and default_setting_subcategory = 'recordings'
              and default_setting_enabled = true
            order by default_setting_uuid
            limit 1
            """
        )

    for row in await fetch_if_present(
        conn,
        "v_recordings",
        """
        select recording_uuid, recording_name, recording_filename
        from v_recordings
        where domain_uuid = $1
        """,
        domain_uuid,
    ):
        filename = row["recording_filename"]
        if not filename:
            continue
        add_unique(
            buckets["recordings"],
            item(
                uuid=row["recording_uuid"],
                name=row["recording_name"],
                label=join_label(row["recording_name"] or filename),
                action=app_action(select, "lua", f"streamfile.lua {filename}"),
            ),
        )
        playback_target = filename
        if recording_path:
            playback_target = f"{str(recording_path).rstrip('/')}/{domain_name}/{filename}"
        add_unique(
            buckets["playback"],
            item(
                uuid=row["recording_uuid"],
                name=row["recording_name"],
                label=join_label(row["recording_name"] or filename),
                action=app_action(select, "playback", str(playback_target)),
            ),
        )

    for row in await fetch_if_present(
        conn,
        "v_phrases",
        """
        select phrase_uuid, phrase_name
        from v_phrases
        where domain_uuid = $1 and phrase_enabled = true
        """,
        domain_uuid,
    ):
        add_unique(
            buckets["phrases"],
            item(
                uuid=row["phrase_uuid"],
                name=row["phrase_name"],
                label=join_label(row["phrase_name"]),
                action=app_action(select, "phrase", str(row["phrase_uuid"])),
            ),
        )

    for row in await fetch_if_present(
        conn,
        "v_bridges",
        """
        select bridge_uuid, bridge_name, bridge_destination, bridge_description
        from v_bridges
        where domain_uuid = $1 and bridge_enabled = true
        """,
        domain_uuid,
    ):
        destination = row["bridge_destination"]
        if not destination:
            continue
        add_unique(
            buckets["bridges"],
            item(
                uuid=row["bridge_uuid"],
                name=row["bridge_name"],
                label=join_label(row["bridge_name"], row["bridge_description"]),
                action=app_action(select, "bridge", str(destination)),
            ),
        )

    for row in await fetch_if_present(
        conn,
        "v_destinations",
        """
        select destination_uuid, destination_number, destination_context, destination_description
        from v_destinations
        where (domain_uuid = $1 or domain_uuid is null)
          and destination_type in ('outbound', 'local')
          and destination_enabled = true
        """,
        domain_uuid,
    ):
        number = row["destination_number"]
        if not number:
            continue
        context = context_for(row["destination_context"], domain_name)
        add_unique(
            buckets["destinations"],
            item(
                uuid=row["destination_uuid"],
                name=row["destination_description"],
                extension=number,
                label=join_label(number, row["destination_description"]),
                action=transfer_action(select, str(number), context),
            ),
        )

    if await table_exists(conn, "v_dialplans") and await table_exists(conn, "v_domains"):
        for row in await conn.fetch(
            """
            select e.dialplan_uuid, e.dialplan_name, e.dialplan_number, e.dialplan_description, d.domain_name
            from v_dialplans e
            join v_domains d on d.domain_uuid = e.domain_uuid
            where e.domain_uuid = $1
              and e.dialplan_destination = true
              and e.dialplan_number <> ''
              and e.dialplan_enabled = true
            """,
            domain_uuid,
        ):
            number = row["dialplan_number"]
            context = context_for(row["domain_name"], domain_name)
            add_unique(
                buckets["dialplans"],
                item(
                    uuid=row["dialplan_uuid"],
                    name=row["dialplan_name"],
                    extension=number,
                    label=join_label(row["dialplan_name"], row["dialplan_description"]),
                    action=transfer_action(select, str(number), context),
                ),
            )

    for row in await fetch_if_present(
        conn,
        "v_vars",
        """
        select var_uuid, var_name, var_value
        from v_vars
        where var_category = 'Tones' and (var_enabled = true or var_enabled is null)
        """,
    ):
        value = row["var_value"]
        if not value:
            continue
        add_unique(
            buckets["tones"],
            item(
                uuid=row["var_uuid"],
                name=row["var_name"],
                label=join_label(row["var_name"]),
                action=app_action(select, "playback", f"tone_stream://{value}"),
            ),
        )

    other_actions = (
        ("check_voicemail", "*98", f"*98 XML {domain_name}"),
        ("company_directory", "*411", f"*411 XML {domain_name}"),
        ("hangup", None, "hangup"),
        ("record", "*732", f"*732 XML {domain_name}"),
    )
    for name, extension, destination in other_actions:
        if select == "ivr":
            action = f"menu-exec-app:transfer {destination}"
        else:
            action = f"transfer:{destination}"
        add_unique(
            buckets["other"],
            item(
                name=name,
                extension=extension,
                label=name.replace("_", " "),
                action=action,
            ),
        )

    groups: list[dict[str, Any]] = []
    for name in GROUP_ORDER:
        if group and name != group:
            continue
        rows = buckets[name]
        if not rows:
            continue
        rows.sort(key=lambda row: (natural_key(row.get("extension")), natural_key(row.get("label"))))
        groups.append({"name": name, "label": GROUP_LABELS[name], "items": rows})
    return groups


async def destination_catalog(
    domain_uuid: str,
    domain_name: str,
    kind: str,
    select: str,
    group: str | None,
) -> dict[str, Any]:
    if select not in SELECT_TYPES:
        raise ApiError(400, "Invalid select")
    if group and group not in GROUP_LABELS:
        raise ApiError(400, "Invalid group")
    async with acquire() as conn:
        destinations = await legacy_destinations(conn, domain_uuid, kind)
        groups = await catalog_groups(conn, domain_uuid, domain_name, select, group)
    return {
        "destinations": destinations,
        "domain_name": domain_name,
        "select": select,
        "groups": groups,
    }
