from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _parse_conf(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def _xml_param(path: Path, name: str) -> str | None:
    if not path.is_file():
        return None
    needle = f'name="{name}"'
    for line in path.read_text().splitlines():
        if needle not in line or "value=" not in line:
            continue
        start = line.find('value="')
        if start < 0:
            continue
        start += len('value="')
        end = line.find('"', start)
        if end > start:
            return line[start:end]
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FUSIONPBX_API_", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8089
    config_path: str = "/etc/fusionpbx/config.conf"
    event_socket_path: str = "/etc/freeswitch/autoload_configs/event_socket.conf.xml"
    database_dsn: str | None = None
    cache_dir: str | None = None
    esl_host: str | None = None
    esl_port: int | None = None
    esl_password: str | None = None
    api_conf_path: str = "/etc/fusionpbx/api.conf"
    recordings_dir: str = "/var/lib/freeswitch/recordings"
    voicemail_dir: str = "/var/lib/freeswitch/storage/voicemail"
    fax_dir: str = "/var/lib/freeswitch/storage/fax"
    template_dir: str = "/var/www/fusionpbx/resources/templates/provision"
    fusionpbx_dir: str = "/var/www/fusionpbx"
    dialplan_template_dir: str | None = None
    message_hostname: str | None = None
    message_cursor_path: str = "/tmp/fusionpbx-api-message-cursor"

    def fusion_conf(self) -> dict[str, str]:
        return _parse_conf(Path(self.config_path))

    def dsn(self) -> str:
        if self.database_dsn:
            return self.database_dsn
        conf = self.fusion_conf()
        user = conf.get("database.0.username", "fusionpbx")
        password = conf.get("database.0.password", "")
        host = conf.get("database.0.host", "127.0.0.1")
        port = conf.get("database.0.port", "5432")
        name = conf.get("database.0.name", "fusionpbx")
        return f"postgresql://{user}:{password}@{host}:{port}/{name}"

    def cache_location(self) -> str:
        if self.cache_dir:
            return self.cache_dir
        return self.fusion_conf().get("cache.location", "/var/cache/fusionpbx")

    def cache_method(self) -> str:
        return self.fusion_conf().get("cache.method", "file")

    def switch_event_socket(self) -> tuple[str, int, str]:
        host = self.esl_host or _xml_param(Path(self.event_socket_path), "listen-ip") or "127.0.0.1"
        if host in {"0.0.0.0", "::"}:
            host = "127.0.0.1"
        port = self.esl_port or int(_xml_param(Path(self.event_socket_path), "listen-port") or "8021")
        password = self.esl_password or _xml_param(Path(self.event_socket_path), "password") or "ClueCon"
        return host, port, password


@lru_cache
def get_settings() -> Settings:
    return Settings()
