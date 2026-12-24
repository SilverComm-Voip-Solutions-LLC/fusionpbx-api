# FusionPBX API verification map

This directory is the maintained source for verifying the HTTP API. Read this index, then use the matching feature file.

## Baseline preconditions

- Launch the API with `control-fusionpbx-api launch`.
- Seed domain `11111111-1111-1111-1111-111111111111` and key `verify-api-key-32-characters-ok` exist.
- Run `control-fusionpbx-api doctor` and require `/health` plus an authenticated extension list.
- Never drive an instance that failed doctor.

## Driving conventions

- Start from the baseline unless a feature lists another precondition.
- Call `/app/api/7/...` with `key` in the query string.
- Keep UUIDs from the create response for later reads and deletes.
- Leave proof files in `.audit/verify-evidence/`.

## Proof and skip reporting

- Capture the request result and a second read of the stored row.
- Report an unreachable path with the command and the unmet precondition.
- Do not treat a different endpoint as proof of a skipped one.

## Feature entry contract

Each feature file starts with an H1 and one paragraph. It then uses `Sub-features`, `How to get to it (user POV)`, `Driving it with control-fusionpbx-api`, and `Gotchas`.

## Features

- [Authenticate](./auth.md) covers missing keys and a valid key.
- [Manage extensions](./extensions.md) covers create, list, get, and delete.
- [Create a domain](./domains.md) covers domain insert and upgrade.
- [Route a destination](./destinations.md) covers destination plus dialplan writes.
- [Read the destination catalog](./destination-catalog.md) covers `get_destinations` groups and action strings.
- [Manage settings](./settings.md) covers global defaults, domain overrides, and resolved `get_settings`.
