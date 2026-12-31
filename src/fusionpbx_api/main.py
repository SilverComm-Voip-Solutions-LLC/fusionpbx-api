from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from fusionpbx_api import db
from fusionpbx_api.auth import Principal, authenticate
from fusionpbx_api.crud import delete_row, get_row, list_rows, load_table, upsert_payload
from fusionpbx_api.errors import ApiError
from fusionpbx_api.media import attach_base64, write_base64
from fusionpbx_api.plugins import PLUGINS, api_key
from fusionpbx_api.query import parse_query
from fusionpbx_api.schema import permission_name
from fusionpbx_api.settings import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()
    yield
    await db.disconnect()


app = FastAPI(title="FusionPBX API", version="7", lifespan=lifespan)


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=exc.detail)


@app.get("/health")
async def health() -> dict[str, str]:
    async with db.acquire() as conn:
        await conn.fetchval("select 1")
    return {"status": "ok"}


@app.api_route("/app/api/7/{resource}", methods=["GET", "POST", "DELETE"])
@app.api_route("/app/api/7/{resource}/{item_uuid}", methods=["GET", "POST", "DELETE"])
async def dispatch(resource: str, request: Request, item_uuid: str | None = None) -> Any:
    if resource == "api_key" and not request.query_params.get("key") and not request.headers.get("authorization"):
        return await api_key(request, Principal("", "", "", frozenset(), frozenset()))
    principal = await authenticate(request)
    if resource in PLUGINS:
        return await PLUGINS[resource](request, principal)
    if resource == "time_conditions":
        return await _time_conditions(request, principal, item_uuid)
    table = await load_table(resource)
    params: dict[str, list[str]] = {}
    for key in request.query_params:
        params[key] = request.query_params.getlist(key)
    if request.method == "GET":
        principal.require(permission_name(resource, "view"))
        if item_uuid:
            row = await get_row(table, item_uuid, principal, request.query_params.get("domain_uuid"))
            return [attach_base64(resource, row)]
        spec = parse_query(params, principal, table)
        rows = await list_rows(table, spec, principal)
        return {resource: [attach_base64(resource, row) for row in rows]}
    if request.method == "DELETE":
        if not item_uuid:
            raise ApiError(400, "UUID required")
        await delete_row(table, item_uuid, principal, request.query_params.get("domain_uuid"))
        return {"code": "200", "message": "OK"}
    payload = await request.json()
    if not isinstance(payload, dict):
        raise ApiError(400, "JSON object required")
    if item_uuid:
        rows = payload.get(resource)
        if isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict):
            rows[0].setdefault(table.primary_key, item_uuid)
    written = await upsert_payload(payload, principal, request.query_params.get("domain_uuid"))
    await store_uploaded_files(payload)
    return written


async def _time_conditions(request: Request, principal: Principal, item_uuid: str | None) -> Any:
    from fusionpbx_api.query import parse_query
    from fusionpbx_api.time_conditions import (
        delete_time_condition,
        get_time_condition,
        list_time_conditions,
        save_time_conditions,
        time_condition_table,
    )

    table = time_condition_table()
    params: dict[str, list[str]] = {}
    for key in request.query_params:
        params[key] = request.query_params.getlist(key)
    if request.method == "GET":
        principal.require("time_condition_view")
        if item_uuid:
            row = await get_time_condition(item_uuid, principal, request.query_params.get("domain_uuid"))
            return [row]
        spec = parse_query(params, principal, table)
        rows = await list_time_conditions(spec, principal)
        return {"time_conditions": rows}
    if request.method == "DELETE":
        if not item_uuid:
            raise ApiError(400, "UUID required")
        await delete_time_condition(item_uuid, principal, request.query_params.get("domain_uuid"))
        return {"code": "200", "message": "OK"}
    payload = await request.json()
    if not isinstance(payload, dict):
        raise ApiError(400, "JSON object required")
    if item_uuid:
        rows = payload.get("time_conditions")
        if isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict):
            rows[0].setdefault("time_condition_uuid", item_uuid)
            rows[0].setdefault("dialplan_uuid", item_uuid)
    return await save_time_conditions(payload, principal, request.query_params.get("domain_uuid"))


async def store_uploaded_files(payload: dict[str, Any]) -> None:
    settings = get_settings()
    uploads = {
        "recordings": (Path(settings.recordings_dir), "recording_base64", "recording_filename"),
        "fax_queue": (Path(settings.fax_dir), "fax_base64", "fax_filename"),
    }
    for resource, (directory, encoded_key, name_key) in uploads.items():
        rows = payload.get(resource)
        if not isinstance(rows, list):
            continue
        for row in rows:
            if isinstance(row, dict) and row.get(encoded_key) and row.get(name_key):
                write_base64(directory, str(row[name_key]), str(row[encoded_key]))


def run() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run("fusionpbx_api.main:app", host=settings.host, port=settings.port)
