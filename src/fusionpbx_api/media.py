import base64
from pathlib import Path
from typing import Any

from fusionpbx_api.settings import get_settings

MEDIA = {
    "recordings": ("recording_base64", "recording_filename"),
    "voicemail_messages": ("message_base64", None),
    "voicemail_greetings": ("greeting_base64", "greeting_filename"),
    "fax_files": ("fax_base64", "fax_file_path"),
}


def _roots() -> list[Path]:
    settings = get_settings()
    return [Path(settings.recordings_dir), Path(settings.voicemail_dir), Path(settings.fax_dir)]


def find_file(row: dict[str, Any], filename_key: str | None) -> Path | None:
    candidates: list[Path] = []
    if filename_key and row.get(filename_key):
        candidates.append(Path(str(row[filename_key])))
    for key in ("recording_filename", "greeting_filename", "fax_file_path", "fax_file", "message_file"):
        if row.get(key):
            candidates.append(Path(str(row[key])))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
        for root in _roots():
            nested = root / candidate.name
            if nested.is_file():
                return nested
            if candidate.is_absolute():
                continue
            joined = root / candidate
            if joined.is_file():
                return joined
    return None


def attach_base64(resource: str, row: dict[str, Any]) -> dict[str, Any]:
    spec = MEDIA.get(resource)
    if spec is None:
        return row
    field, filename_key = spec
    if row.get(field):
        return row
    path = find_file(row, filename_key)
    if path is None:
        return row
    row[field] = base64.b64encode(path.read_bytes()).decode()
    return row


def read_bytes(row: dict[str, Any], filename_key: str | None, encoded: str | None) -> bytes | None:
    if encoded:
        return base64.b64decode(encoded)
    path = find_file(row, filename_key)
    if path is None:
        return None
    return path.read_bytes()


def write_base64(directory: Path, filename: str, payload: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / Path(filename).name
    target.write_bytes(base64.b64decode(payload))
    return target


def delete_media(resource: str, row: dict[str, Any]) -> None:
    spec = MEDIA.get(resource)
    if spec is None:
        return
    path = find_file(row, spec[1])
    if path is not None and path.is_file():
        path.unlink()
