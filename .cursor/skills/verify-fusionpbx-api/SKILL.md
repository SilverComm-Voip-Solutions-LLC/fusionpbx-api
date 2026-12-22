---
name: verify-fusionpbx-api
description: Drive the FusionPBX REST API over HTTP and capture request and database proof. Use when verifying /app/api/7 behavior against the Docker Postgres stack.
---

# Verify FusionPBX API

Primary surface is the HTTP API at `/app/api/7`. There is no browser UI.

Helper: `.cursor/skills/verify-fusionpbx-api/scripts/control-fusionpbx-api`

## Launch

From the repo root:

```bash
.cursor/skills/verify-fusionpbx-api/scripts/control-fusionpbx-api launch
```

This starts Docker Postgres on `127.0.0.1:55432` if needed, then starts uvicorn on `127.0.0.1:18089` when `/health` is down. Ready means `GET /health` returns `{"status":"ok"}` after Postgres accepted the schema and seed.

Teardown of a process this helper started:

```bash
.cursor/skills/verify-fusionpbx-api/scripts/control-fusionpbx-api cleanup
```

Do not stop a server you did not start. Do not use host networking. This Docker stack is a schema stand-in. A real PBX also has FreeSWITCH ESL and the full FusionPBX schema.

## Doctor

```bash
.cursor/skills/verify-fusionpbx-api/scripts/control-fusionpbx-api doctor
```

Doctor checks `/health`, confirms a missing key returns 401, and confirms the seed API key can list extensions.

## Drive

```bash
.cursor/skills/verify-fusionpbx-api/scripts/control-fusionpbx-api drive extensions
```

Use the feature map under `features/` for other journeys. Drive the public HTTP paths. Do not write rows through SQL during a proof.

## Evidence

Write proof under `.audit/verify-evidence/<run-id>/<feature>/`. Keep the create response, the list response, and the delete response. A list that contains the created `extension_uuid` is the persistence check.

## Cleanup

Cleanup stops only the uvicorn pid recorded in `/tmp/fusionpbx-api-verify.pid`. Leave Postgres running unless the caller started it for a disposable run. Never delete evidence.

## Isolation

Two API processes can run if they use different ports and cache dirs. They must not share the seed domain if both mutate extension `1099`. Give each run its own extension UUID.
