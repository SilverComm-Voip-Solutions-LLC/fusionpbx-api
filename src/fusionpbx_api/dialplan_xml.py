"""Build FreeSWITCH dialplan XML the way FusionPBX does."""

from __future__ import annotations

from html import escape
from typing import Any

TIME_TYPES = frozenset(
    {
        "hour",
        "minute",
        "minute-of-day",
        "mday",
        "mweek",
        "mon",
        "time-of-day",
        "yday",
        "year",
        "wday",
        "week",
        "date-time",
    }
)

APP_UUIDS = {
    "time_conditions": "4b821450-926b-175a-af93-a03c441818b1",
    "call_flows": "b1b70f85-6b42-429b-8c5a-60c8b02b7d14",
    "ivr_menus": "a5788e9b-58bc-bd1b-df59-fff5d51253ab",
    "ring_groups": "1d61fb65-1eec-bc73-a6ee-a6203b4fe6f2",
    "call_center_queues": "95788e50-9500-079e-2807-fd530b0ea370",
    "conferences": "b81412e8-7253-91f4-e48e-42fc2c9a38d9",
    "conference_centers": "b81412e8-7253-91f4-e48e-42fc2c9a38d9",
    "fax": "24108154-4ac3-1db6-1551-4731703a4440",
    "fifo": "16589224-c876-aeb3-f59f-523a1c0801f7",
    "destinations_inbound": "c03b422e-13a8-bd1b-e42b-b6b9b4d27ce4",
    "destinations_local": "b5242951-686f-448f-8b4e-5031ba0601a4",
    "call_block": "b1b31930-d0ee-4395-a891-04df94599f1f",
}

LINKED_DIALPLAN_RESOURCES = frozenset(
    {
        "destinations",
        "ivr_menus",
        "ring_groups",
        "call_flows",
        "call_center_queues",
        "conferences",
        "conference_centers",
        "fax",
        "fifo",
    }
)

WRITE_DIALPLAN_RESOURCES = LINKED_DIALPLAN_RESOURCES | {"time_conditions", "call_block"}


def is_truthy(value: Any) -> bool:
    if value is True:
        return True
    if value is False or value is None:
        return False
    return str(value).strip().lower() in {"true", "t", "1", "yes", "on"}


def xml_escape(value: Any) -> str:
    return escape("" if value is None else str(value), quote=True)


def xml_sanitize(value: Any) -> str:
    text = "" if value is None else str(value)
    while "${" in text:
        start = text.find("${")
        end = text.find("}", start)
        if end < 0:
            break
        text = text[:start] + text[end + 1 :]
    return xml_escape(text)


def flag_text(value: Any, default: str = "false") -> str:
    if value is None or value == "":
        return default
    return "true" if is_truthy(value) else "false"


def split_action(value: Any) -> tuple[str, str]:
    text = "" if value is None else str(value).strip()
    if not text:
        return "", ""
    if ":" in text:
        app, data = text.split(":", 1)
        return app, data
    return text, ""


def join_action(app: Any, data: Any) -> str:
    app_text = "" if app is None else str(app)
    data_text = "" if data is None else str(data)
    if not app_text:
        return ""
    if data_text or app_text == "hangup":
        return f"{app_text}:{data_text}"
    return app_text


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _enabled_detail(value: Any) -> bool:
    if value is None or value == "":
        return True
    return is_truthy(value)


def xml_from_details(dialplan: dict[str, Any], details: list[dict[str, Any]]) -> str:
    """Rebuild dialplan_xml from dialplan_details, matching FusionPBX dialplan::xml()."""
    rows = [row for row in details if _enabled_detail(row.get("dialplan_detail_enabled"))]
    rows.sort(
        key=lambda row: (
            int(row.get("dialplan_detail_group") or 0),
            {"condition": 0, "regex": 1, "action": 2, "anti-action": 3}.get(
                _text(row.get("dialplan_detail_tag")), 100
            ),
            int(row.get("dialplan_detail_order") or 0),
        )
    )
    if not rows:
        return ""

    name = _text(dialplan.get("dialplan_name"))
    continue_flag = flag_text(dialplan.get("dialplan_continue"), "false")
    dialplan_uuid = _text(dialplan.get("dialplan_uuid"))
    xml = f'<extension name="{name}" continue="{continue_flag}" uuid="{dialplan_uuid}">\n'

    previous_group: str | None = None
    condition_tag_status = "closed"
    condition = ""
    condition_attribute = ""
    condition_break = ""

    for row in rows:
        tag = _text(row.get("dialplan_detail_tag"))
        detail_type = _text(row.get("dialplan_detail_type"))
        data = _text(row.get("dialplan_detail_data")).replace("$$", "$")
        detail_break = _text(row.get("dialplan_detail_break"))
        inline = row.get("dialplan_detail_inline")
        group = _text(row.get("dialplan_detail_group") or "0")
        detail_inline = f' inline="{inline}"' if inline not in (None, "", False) else ""

        if previous_group is not None and previous_group != group and condition_tag_status != "closed":
            xml, condition, condition_attribute, condition_tag_status = _close_condition(
                xml, condition, condition_attribute, condition_break, condition_tag_status
            )

        if tag in {"condition", "regex"}:
            condition_type = "time" if detail_type in TIME_TYPES else "default"
            if condition_tag_status == "open":
                if condition and condition.endswith(">"):
                    xml += condition + "\n"
                    condition = ""
                    condition_tag_status = "closed"
                elif condition:
                    xml += condition + "/>\n"
                    condition = ""
                    condition_tag_status = "closed"
                elif condition_attribute and condition_type != "time":
                    xml += f"\t<condition {condition_attribute}{condition_break}/>\n"
                    condition_attribute = ""
                    condition_tag_status = "closed"
            condition_break = f' break="{detail_break}"' if detail_break else ""
            if condition_type == "default":
                if tag == "condition" and detail_type == "regex":
                    condition = f'\t<condition regex="{data}"{condition_break}>'
                elif tag == "regex":
                    condition = f'\t\t<regex field="{detail_type}" expression="{data}"{condition_break}/>'
                else:
                    condition = f'\t<condition field="{detail_type}" expression="{data}"{condition_break}'
            else:
                condition_attribute = f'{condition_attribute}{detail_type}="{data}" '
                condition = ""
            condition_tag_status = "open"

        if tag in {"action", "anti-action"} and condition_tag_status == "open":
            if condition_attribute:
                xml += f"\t<condition {condition_attribute}{condition_break}>\n"
                condition_attribute = ""
            elif condition and condition.endswith(">"):
                xml += condition + "\n"
                condition = ""
            elif condition:
                xml += condition + ">\n"
                condition = ""

        if tag == "action":
            xml += f'\t\t<action application="{detail_type}" data="{data}"{detail_inline}/>\n'
        elif tag == "anti-action":
            xml += f'\t\t<anti-action application="{detail_type}" data="{data}"{detail_inline}/>\n'

        previous_group = group

    if condition_tag_status == "open":
        xml, _, _, _ = _close_condition(
            xml, condition, condition_attribute, condition_break, condition_tag_status
        )
    xml += "</extension>\n"
    return xml


def _close_condition(
    xml: str,
    condition: str,
    condition_attribute: str,
    condition_break: str,
    condition_tag_status: str,
) -> tuple[str, str, str, str]:
    if condition_attribute:
        xml += f"\t<condition {condition_attribute}{condition_break}/>\n"
    elif condition and condition.endswith(">"):
        xml += condition + "\n"
    elif condition:
        xml += condition + "/>\n"
    elif condition_tag_status != "closed":
        xml += "\t</condition>\n"
    return xml, "", "", "closed"


def call_flow_xml(row: dict[str, Any], dialplan_uuid: str) -> str:
    name = xml_sanitize(row.get("call_flow_name"))
    extension = _text(row.get("call_flow_extension")).replace("*", "\\*").replace("+", "\\+")
    feature = _text(row.get("call_flow_feature_code"))
    if feature and not feature.startswith("flow+"):
        feature = "(?:flow+)?" + feature
    feature = feature.replace("*", "\\*").replace("+", "\\+")
    xml = f'<extension name="{name}" continue="" uuid="{xml_sanitize(dialplan_uuid)}">\n'
    if row.get("call_flow_feature_code"):
        xml += (
            f'\t<condition field="destination_number" expression="^{xml_sanitize(feature)}$" break="on-true">\n'
            '\t\t<action application="answer" data=""/>\n'
            '\t\t<action application="sleep" data="200"/>\n'
            '\t\t<action application="set" data="feature_code=true"/>\n'
            f'\t\t<action application="set" data="call_flow_uuid={xml_sanitize(row.get("call_flow_uuid"))}"/>\n'
            '\t\t<action application="lua" data="call_flow.lua"/>\n'
            "\t</condition>\n"
        )
    xml += (
        f'\t<condition field="destination_number" expression="^{xml_sanitize(extension)}$">\n'
        f'\t\t<action application="set" data="call_flow_uuid={xml_sanitize(row.get("call_flow_uuid"))}"/>\n'
        '\t\t<action application="lua" data="call_flow.lua"/>\n'
        "\t</condition>\n"
        "</extension>\n"
    )
    return xml


def ivr_menu_xml(row: dict[str, Any], dialplan_uuid: str, settings: dict[str, Any] | None = None) -> str:
    settings = settings or {}
    ivr_settings = settings.get("ivr_menu") if isinstance(settings.get("ivr_menu"), dict) else {}
    name = xml_sanitize(row.get("ivr_menu_name"))
    extension = xml_sanitize(row.get("ivr_menu_extension"))
    xml = f'<extension name="{name}" continue="false" uuid="{xml_sanitize(dialplan_uuid)}">\n'
    xml += f'\t<condition field="destination_number" expression="^{extension}$">\n'
    xml += '\t\t<action application="ring_ready" data=""/>\n'
    if is_truthy(ivr_settings.get("answer")):
        xml += '\t\t<action application="answer" data=""/>\n'
    xml += '\t\t<action application="sleep" data="1000"/>\n'
    xml += '\t\t<action application="set" data="hangup_after_bridge=true"/>\n'
    ringback = row.get("ivr_menu_ringback")
    if ringback:
        xml += f'\t\t<action application="set" data="ringback={xml_escape(ringback)}"/>\n'
    language = row.get("ivr_menu_language")
    if language:
        dialect = row.get("ivr_menu_dialect") or "us"
        voice = row.get("ivr_menu_voice") or "callie"
        xml += (
            f'\t\t<action application="set" data="sound_prefix=$$${{sounds_dir}}/'
            f'{xml_sanitize(language)}/{xml_sanitize(dialect)}/{xml_sanitize(voice)}" inline="true"/>\n'
        )
        xml += f'\t\t<action application="set" data="default_language={xml_sanitize(language)}" inline="true"/>\n'
        xml += f'\t\t<action application="set" data="default_dialect={xml_sanitize(dialect)}" inline="true"/>\n'
        xml += f'\t\t<action application="set" data="default_voice={xml_sanitize(voice)}" inline="true"/>\n'
    if ringback:
        xml += f'\t\t<action application="set" data="transfer_ringback={xml_escape(ringback)}"/>\n'
    xml += f'\t\t<action application="set" data="ivr_menu_uuid={xml_sanitize(row.get("ivr_menu_uuid"))}"/>\n'
    if str(ivr_settings.get("application") or "") == "lua":
        xml += '\t\t<action application="lua" data="ivr_menu.lua"/>\n'
    else:
        prefix = row.get("ivr_menu_cid_prefix")
        if prefix:
            xml += (
                f'\t\t<action application="set" data="caller_id_name={xml_sanitize(prefix)}#${{caller_id_name}}"/>\n'
            )
            xml += '\t\t<action application="set" data="effective_caller_id_name=${caller_id_name}"/>\n'
        xml += f'\t\t<action application="ivr" data="{xml_sanitize(row.get("ivr_menu_uuid"))}"/>\n'
    if row.get("ivr_menu_exit_app"):
        xml += (
            f'\t\t<action application="{xml_sanitize(row.get("ivr_menu_exit_app"))}" '
            f'data="{xml_sanitize(row.get("ivr_menu_exit_data"))}"/>\n'
        )
    xml += "\t</condition>\n</extension>\n"
    return xml


def ring_group_xml(row: dict[str, Any], dialplan_uuid: str, settings: dict[str, Any] | None = None) -> str:
    settings = settings or {}
    ring_settings = settings.get("ring_group") if isinstance(settings.get("ring_group"), dict) else {}
    ring_ready = ring_settings.get("ring_ready", True)
    xml = (
        f'<extension name="{xml_sanitize(row.get("ring_group_name"))}" continue="" '
        f'uuid="{xml_sanitize(dialplan_uuid)}">\n'
        f'\t<condition field="destination_number" expression="^{xml_sanitize(row.get("ring_group_extension"))}$">\n'
    )
    if ring_ready is not False and str(ring_ready).lower() not in {"false", "0", "f"}:
        xml += '\t\t<action application="ring_ready" data=""/>\n'
    xml += f'\t\t<action application="set" data="ring_group_uuid={xml_sanitize(row.get("ring_group_uuid"))}"/>\n'
    xml += '\t\t<action application="set" data="record_stereo=true"/>\n'
    xml += '\t\t<action application="lua" data="app.lua ring_groups"/>\n'
    xml += "\t</condition>\n</extension>\n"
    return xml


def conference_xml(row: dict[str, Any], dialplan_uuid: str, domain_name: str) -> str:
    pin = row.get("conference_pin_number")
    pin_suffix = f"+{pin}" if pin else ""
    profile = row.get("conference_profile") or "default"
    flags = row.get("conference_flags") or ""
    extension = xml_sanitize(row.get("conference_extension"))
    xml = (
        f'<extension name="{xml_sanitize(row.get("conference_name"))}" continue="" '
        f'uuid="{xml_sanitize(dialplan_uuid)}">\n'
        f'\t<condition field="destination_number" expression="^{extension}$">\n'
        '\t\t<action application="answer" data=""/>\n'
        f'\t\t<action application="set" data="conference_uuid={xml_sanitize(row.get("conference_uuid"))}" inline="true"/>\n'
        f'\t\t<action application="set" data="conference_extension={extension}" inline="true"/>\n'
        f'\t\t<action application="conference" data="{extension}@{xml_sanitize(domain_name)}@'
        f'{xml_sanitize(profile)}{xml_sanitize(pin_suffix)}+flags{{\'{xml_sanitize(flags)}\'}}"/>\n'
        "\t</condition>\n</extension>\n"
    )
    return xml


def conference_center_xml(row: dict[str, Any], dialplan_uuid: str) -> str:
    extension = xml_sanitize(row.get("conference_center_extension"))
    pin_length = row.get("conference_center_pin_length")
    xml = (
        f'<extension name="{xml_sanitize(row.get("conference_center_name"))}" continue="" '
        f'uuid="{xml_sanitize(dialplan_uuid)}">\n'
    )
    try:
        length = int(pin_length) if pin_length not in (None, "") else 0
    except (TypeError, ValueError):
        length = 0
    if 1 < length < 4:
        xml += (
            f'\t<condition field="destination_number" expression="^({extension})(\\d{{{length}}})$" break="on-true">\n'
            '\t\t<action application="set" data="destination_number=$1"/>\n'
            '\t\t<action application="set" data="pin_number=$2"/>\n'
            '\t\t<action application="lua" data="app.lua conference_center"/>\n'
            "\t</condition>\n"
        )
    xml += (
        f'\t<condition field="destination_number" expression="^{extension}$">\n'
        '\t\t<action application="lua" data="app.lua conference_center"/>\n'
        "\t</condition>\n</extension>\n"
    )
    return xml


def fax_xml(row: dict[str, Any], dialplan_uuid: str, domain_name: str) -> str:
    name = row.get("fax_name") or row.get("fax_extension") or ""
    extension = xml_sanitize(row.get("fax_extension"))
    xml = (
        f'<extension name="{xml_sanitize(name)}" continue="false" uuid="{xml_sanitize(dialplan_uuid)}">\n'
        f'\t<condition field="destination_number" expression="^{extension}$">\n'
        '\t\t<action application="answer" data=""/>\n'
        f'\t\t<action application="set" data="fax_uuid={xml_sanitize(row.get("fax_uuid"))}"/>\n'
        '\t\t<action application="set" data="api_hangup_hook=lua app/fax/resources/scripts/hangup_rx.lua"/>\n'
        '\t\t<action application="set" data="last_fax=${caller_id_number}-${strftime(%Y-%m-%d-%H-%M-%S)}"/>\n'
        f'\t\t<action application="rxfax" data="/var/lib/freeswitch/storage/fax/{xml_sanitize(domain_name)}/'
        f'{extension}/inbox/${{last_fax}}.tif"/>\n'
        '\t\t<action application="hangup" data=""/>\n'
        "\t</condition>\n</extension>\n"
    )
    return xml


def fifo_xml(row: dict[str, Any], dialplan_uuid: str, domain_name: str) -> str:
    extension = _text(row.get("fifo_extension"))
    agent_status = _text(row.get("fifo_agent_status")).replace("*", "\\*")
    agent_queue = _text(row.get("fifo_agent_queue")).replace("*", "\\*")
    queue_name = f"{extension}@{domain_name}"
    xml = (
        f'<extension name="{xml_sanitize(row.get("fifo_name"))}" continue="false" '
        f'uuid="{xml_sanitize(dialplan_uuid)}">\n'
        f'\t<condition field="destination_number" expression="^{xml_sanitize(extension)}$" break="on-true">\n'
        f'\t\t<action application="set" data="fifo_uuid={xml_sanitize(row.get("fifo_uuid"))}" inline="true"/>\n'
        f'\t\t<action application="set" data="fifo_music={xml_sanitize(row.get("fifo_music"))}" inline="true"/>\n'
        f'\t\t<action application="set" data="presence_id={xml_sanitize(extension)}@{xml_sanitize(domain_name)}" inline="true"/>\n'
    )
    strategy = _text(row.get("fifo_strategy"))
    if strategy == "longest_idle_agent":
        xml += '\t\t<action application="set" data="fifo_strategy=waiting_longer" inline="true"/>\n'
    if strategy == "simultaneous":
        xml += '\t\t<action application="set" data="fifo_strategy=more_ppl" inline="true"/>\n'
    if row.get("fifo_exit_key") not in (None, ""):
        xml += f'\t\t<action application="set" data="fifo_caller_exit_key={xml_sanitize(row.get("fifo_exit_key"))}"/>\n'
        xml += '\t\t<action application="set" data="fifo_orbit_dialplan=XML"/>\n'
        xml += f'\t\t<action application="set" data="fifo_orbit_context={xml_sanitize(domain_name)}"/>\n'
        xml += '\t\t<action application="set" data="fifo_caller_exit_to_orbit=true"/>\n'
    xml += (
        '\t\t<action application="answer" data=""/>\n'
        f'\t\t<action application="fifo" data="{xml_sanitize(queue_name)} in"/>\n'
        "\t</condition>\n"
        f'\t<condition field="destination_number" expression="^{xml_sanitize(agent_status)}$" break="on-true">\n'
        f'\t\t<action application="set" data="fifo_uuid={xml_sanitize(row.get("fifo_uuid"))}" inline="true"/>\n'
        f'\t\t<action application="set" data="fifo_name={xml_sanitize(queue_name)}" inline="true"/>\n'
        f'\t\t<action application="set" data="presence_id={xml_sanitize(row.get("fifo_agent_status"))}@{xml_sanitize(domain_name)}" inline="true"/>\n'
        '\t\t<action application="set" data="user_name=${caller_id_number}@${domain_name}" inline="true"/>\n'
        '\t\t<action application="set" data="pin_number=" inline="true"/>\n'
        '\t\t<action application="lua" data="app/fifo/resources/scripts/member.lua"/>\n'
        "\t</condition>\n"
        f'\t<condition field="destination_number" expression="^{xml_sanitize(agent_queue)}$" break="on-true">\n'
        f'\t\t<action application="set" data="fifo_uuid={xml_sanitize(row.get("fifo_uuid"))}" inline="true"/>\n'
        f'\t\t<action application="set" data="fifo_music={xml_sanitize(row.get("fifo_music"))}" inline="true"/>\n'
        f'\t\t<action application="set" data="presence_id={xml_sanitize(row.get("fifo_agent_queue"))}@{xml_sanitize(domain_name)}" inline="true"/>\n'
        '\t\t<action application="answer" data=""/>\n'
        f'\t\t<action application="fifo" data="{xml_sanitize(queue_name)} out wait"/>\n'
        "\t</condition>\n</extension>\n"
    )
    return xml


def call_center_xml(row: dict[str, Any], dialplan_uuid: str, domain_name: str, sounds_dir: str = "") -> str:
    extension = xml_sanitize(row.get("queue_extension"))
    language = xml_sanitize(row.get("queue_language") or "en")
    dialect = xml_sanitize(row.get("queue_dialect") or "us")
    voice = xml_sanitize(row.get("queue_voice") or "callie")
    xml = (
        f'<extension name="{xml_sanitize(row.get("queue_name"))}" continue="" uuid="{xml_sanitize(dialplan_uuid)}">\n'
    )
    if row.get("queue_limit"):
        xml += (
            f'\t<condition field="destination_number" expression="^(callcenter\\+)?{extension}$" break="on-false">\n'
            f'\t\t<action application="limit" data="hash inbound ${{destination_number}} {xml_sanitize(row.get("queue_limit"))} !NORMAL_CIRCUIT_CONGESTION"/>\n'
            "\t</condition>\n"
        )
    xml += (
        '\t<condition field="destination_number" expression="^([^#]+#)(.*)$" break="never">\n'
        '\t\t<action application="set" data="caller_id_name=$2"/>\n'
        "\t</condition>\n"
        f'\t<condition field="destination_number" expression="^(callcenter\\+)?{extension}$">\n'
        '\t\t<action application="answer" data=""/>\n'
        f'\t\t<action application="set" data="sound_prefix={xml_escape(sounds_dir)}/{language}/{dialect}/{voice}"/>\n'
    )
    if row.get("call_center_queue_uuid"):
        xml += (
            f'\t\t<action application="set" data="call_center_queue_uuid={xml_sanitize(row.get("call_center_queue_uuid"))}"/>\n'
        )
    if str(row.get("queue_extension") or "").isdigit():
        xml += f'\t\t<action application="set" data="queue_extension={extension}"/>\n'
    xml += (
        '\t\t<action application="set" data="cc_export_vars=${cc_export_vars},call_center_queue_uuid,sip_h_Alert-Info,sound_prefix"/>\n'
        '\t\t<action application="set" data="hangup_after_bridge=true"/>\n'
    )
    if row.get("queue_time_base_score_sec") not in (None, ""):
        xml += (
            f'\t\t<action application="set" data="cc_base_score={xml_sanitize(row.get("queue_time_base_score_sec"))}"/>\n'
        )
    greeting = row.get("queue_greeting")
    if greeting:
        xml += '\t\t<action application="sleep" data="1000"/>\n'
        parts = str(greeting).split(":", 1)
        if len(parts) == 1:
            xml += f'\t\t<action application="playback" data="{xml_sanitize(greeting)}"/>\n'
        elif parts[0] in {"say", "tone_stream", "phrase"}:
            xml += f'\t\t<action application="{xml_sanitize(parts[0])}" data="{xml_sanitize(parts[1])}"/>\n'
    if row.get("queue_cid_prefix"):
        xml += (
            f'\t\t<action application="set" data="effective_caller_id_name={xml_sanitize(row.get("queue_cid_prefix"))}#${{caller_id_name}}"/>\n'
        )
    if row.get("queue_cc_exit_keys") is not None:
        xml += f'\t\t<action application="set" data="cc_exit_keys={xml_sanitize(row.get("queue_cc_exit_keys"))}"/>\n'
    xml += f'\t\t<action application="callcenter" data="{extension}@{xml_sanitize(domain_name)}"/>\n'
    timeout_app, timeout_data = split_action(row.get("queue_timeout_action"))
    if timeout_app:
        xml += f'\t\t<action application="{xml_sanitize(timeout_app)}" data="{xml_sanitize(timeout_data)}"/>\n'
    xml += "\t</condition>\n</extension>\n"
    return xml


def destination_xml(row: dict[str, Any], dialplan_uuid: str, domain_name: str) -> str:
    name = row.get("destination_description") or row.get("destination_number") or ""
    number = row.get("destination_number_regex") or f"^{row.get('destination_number') or ''}$"
    field = row.get("destination_condition_field") or "destination_number"
    xml = (
        f'<extension name="{xml_sanitize(name)}" continue="false" uuid="{xml_sanitize(dialplan_uuid)}">\n'
        f'\t<condition field="{xml_sanitize(field)}" expression="{xml_sanitize(number)}">\n'
        '\t\t<action application="export" data="call_direction=inbound" inline="true"/>\n'
        f'\t\t<action application="set" data="domain_uuid={xml_sanitize(row.get("domain_uuid"))}" inline="true"/>\n'
        f'\t\t<action application="set" data="domain_name={xml_sanitize(domain_name)}" inline="true"/>\n'
    )
    if row.get("destination_cid_name_prefix"):
        xml += (
            f'\t\t<action application="set" data="effective_caller_id_name={xml_sanitize(row.get("destination_cid_name_prefix"))}#${{caller_id_name}}" inline="true"/>\n'
        )
    if is_truthy(row.get("destination_record")):
        xml += (
            '\t\t<action application="set" data="record_path=${recordings_dir}/${domain_name}/archive/${strftime(%Y)}/${strftime(%b)}/${strftime(%d)}" inline="true"/>\n'
            '\t\t<action application="set" data="record_name=${uuid}.${record_ext}" inline="true"/>\n'
            '\t\t<action application="set" data="record_append=true" inline="true"/>\n'
            '\t\t<action application="set" data="record_in_progress=true" inline="true"/>\n'
            '\t\t<action application="set" data="recording_follow_transfer=true" inline="true"/>\n'
            '\t\t<action application="set" data="record_stereo=true" inline="true"/>\n'
            '\t\t<action application="record_session" data="${record_path}/${record_name}" inline="false"/>\n'
        )
    actions = row.get("destination_actions")
    parsed: list[tuple[str, str]] = []
    if isinstance(actions, str):
        try:
            import json

            actions = json.loads(actions)
        except ValueError:
            actions = None
    if isinstance(actions, list):
        for item in actions:
            if isinstance(item, str):
                parsed.append(split_action(item))
            elif isinstance(item, dict):
                parsed.append(
                    (
                        _text(item.get("destination_app") or item.get("app")),
                        _text(item.get("destination_data") or item.get("data")),
                    )
                )
    if not parsed and row.get("destination_app"):
        parsed.append((_text(row.get("destination_app")), _text(row.get("destination_data"))))
    for app, data in parsed:
        if app:
            xml += f'\t\t<action application="{xml_sanitize(app)}" data="{xml_escape(data)}"/>\n'
    xml += "\t</condition>\n</extension>\n"
    return xml
