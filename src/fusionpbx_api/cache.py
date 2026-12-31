import socket
from pathlib import Path

from fusionpbx_api.esl import EslClient
from fusionpbx_api.settings import get_settings


class Cache:
    def __init__(self) -> None:
        settings = get_settings()
        self.method = settings.cache_method()
        self.location = Path(settings.cache_location())

    def _key(self, key: str) -> str:
        return key.replace(":", ".")

    def delete(self, key: str) -> None:
        file_key = self._key(key)
        if self.method == "file":
            target = self.location / file_key
            if target.exists():
                target.unlink()
            tmp = Path(str(target) + ".tmp")
            if tmp.exists():
                tmp.unlink()
        try:
            client = EslClient()
            client.api(f"memcache delete {file_key}" if self.method == "memcache" else f"memcache delete {file_key}")
        except OSError:
            return

    def flush(self) -> str:
        if self.method == "file" and self.location.is_dir():
            for path in self.location.iterdir():
                if path.is_file():
                    path.unlink()
        try:
            EslClient().api("memcache flush")
        except OSError:
            pass
        return "+OK cache flushed"

    def invalidate_write(self, resource: str, row: dict) -> None:
        if resource in {
            "extensions",
            "destinations",
            "dialplans",
            "ivr_menus",
            "ring_groups",
            "call_flows",
            "time_conditions",
            "call_center_queues",
            "conferences",
            "conference_centers",
            "fax",
            "fifo",
        }:
            context = (
                row.get("user_context")
                or row.get("destination_context")
                or row.get("dialplan_context")
                or row.get("ivr_menu_context")
                or row.get("ring_group_context")
                or row.get("call_flow_context")
                or row.get("queue_context")
                or row.get("conference_context")
            )
            if context:
                self.delete(f"dialplan:{context}")
            number = (
                row.get("destination_number")
                or row.get("dialplan_number")
                or row.get("extension")
                or row.get("call_flow_extension")
                or row.get("ivr_menu_extension")
                or row.get("ring_group_extension")
                or row.get("queue_extension")
                or row.get("conference_extension")
                or row.get("conference_center_extension")
                or row.get("fax_extension")
                or row.get("fifo_extension")
            )
            if context and number:
                self.delete(f"dialplan:{context}:{number}")
            if resource == "extensions" and row.get("user_context") and row.get("extension"):
                self.delete(f"directory:{row['extension']}@{row['user_context']}")
            if resource == "extensions" and row.get("user_context") and row.get("number_alias"):
                self.delete(f"directory:{row['number_alias']}@{row['user_context']}")
            if resource == "ivr_menus" and row.get("ivr_menu_uuid"):
                self.delete(f"configuration:ivr.conf:{row['ivr_menu_uuid']}")
        if resource == "default_settings":
            category = row.get("default_setting_category")
            self.delete("settings_global_")
            if category:
                self.delete(f"settings_global_{category}")
        if resource == "domain_settings" and row.get("domain_uuid"):
            self.delete(f"settings_domain_{row['domain_uuid']}")
        hostname = socket.gethostname()
        self.delete(f"configuration:sofia.conf:{hostname}")
