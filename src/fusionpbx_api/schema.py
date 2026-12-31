from dataclasses import dataclass


RELATIONS: dict[str, list[tuple[str, str]]] = {
    "extensions": [("extension_users", "extension_uuid")],
    "users": [("user_settings", "user_uuid"), ("user_groups", "user_uuid")],
    "devices": [("device_lines", "device_uuid"), ("device_keys", "device_uuid"), ("device_settings", "device_uuid")],
    "destinations": [("dialplans", "dialplan_uuid")],
    "dialplans": [("dialplan_details", "dialplan_uuid")],
    "time_conditions": [("dialplan_details", "dialplan_uuid")],
    "ivr_menus": [("ivr_menu_options", "ivr_menu_uuid")],
    "ring_groups": [("ring_group_destinations", "ring_group_uuid")],
    "call_center_queues": [("call_center_tiers", "queue_name")],
    "conference_centers": [("conference_rooms", "conference_center_uuid")],
    "api_events": [("api_event_headers", "api_event_uuid")],
    "messages": [("message_media", "message_uuid")],
}

ALIASES: dict[str, dict[str, str]] = {
    "devices": {"device_mac_address": "device_address"},
}

OUTPUT_ALIASES: dict[str, dict[str, str]] = {
    "devices": {"device_address": "device_mac_address"},
}

UNSCOPED_TABLES = frozenset({"domains"})

GLOBAL_TABLES = {
    "dialplans": "dialplan_global",
    "groups": "group_global",
    "time_conditions": "time_condition_all",
}

CACHE_FIELDS: dict[str, tuple[str, ...]] = {
    "extensions": ("user_context", "extension"),
    "destinations": ("destination_context", "destination_number"),
    "dialplans": ("dialplan_context",),
    "ivr_menus": ("ivr_menu_context",),
    "ring_groups": ("ring_group_context",),
    "call_flows": ("call_flow_context",),
    "time_conditions": ("dialplan_context",),
    "fifo": ("domain_name",),
    "gateways": (),
    "phrases": ("phrase_language",),
    "sip_profiles": ("sip_profile_name",),
    "call_center_queues": (),
    "conference_centers": (),
}


@dataclass(frozen=True)
class Table:
    resource: str
    name: str
    primary_key: str
    columns: dict[str, str]
    has_domain: bool


def table_name(resource: str) -> str:
    if resource.startswith("view_"):
        return resource
    if resource.startswith("v_"):
        return resource
    return f"v_{resource}"


def singular(word: str) -> str:
    if word.endswith("es"):
        if word.endswith("sses"):
            return word[:-2]
        if word.endswith("ses"):
            return word[:-1]
        if word.endswith("ies"):
            return word[:-3] + "y"
        if len(word) >= 3 and word[-3] in {"x", "s", "z"}:
            return word[:-2]
        if word.endswith("shes") or word.endswith("ches"):
            return word[:-2]
        return word[:-1] if word.endswith("s") else word
    return word[:-1] if word.endswith("s") else word


def permission_stem(resource: str) -> str:
    name = resource[2:] if resource.startswith("v_") else resource
    if name.startswith("view_"):
        name = name[5:]
    return singular(name)


def permission_name(resource: str, action: str) -> str:
    return f"{permission_stem(resource)}_{action}"
