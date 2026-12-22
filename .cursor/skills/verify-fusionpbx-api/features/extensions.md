# Manage extensions

Manage extensions lets a client create a SIP extension, read it back, and delete it through `/app/api/7/extensions`.

## Sub-features

- `ext-create` inserts an extension row.
- `ext-list` returns the new row for the domain.
- `ext-get` returns the same row by UUID.
- `ext-delete` removes the row.

## How to get to it (user POV)

- `POST /app/api/7/extensions` with an `extensions` array.
- `GET /app/api/7/extensions?domain_uuid=...`
- `GET /app/api/7/extensions/{extension_uuid}`
- `DELETE /app/api/7/extensions/{extension_uuid}`

## Driving it with control-fusionpbx-api

Preconditions:

- Doctor reports healthy.
- Domain UUID is `11111111-1111-1111-1111-111111111111`.

- **Create, list, delete.** Run `control-fusionpbx-api drive extensions`. The command writes `create.json`, `list.json`, and `delete.json`. `list.json` contains extension `1099` and the created UUID.
- **Read back by UUID.** After create, `GET /app/api/7/extensions/{uuid}` returns a one-item array whose `extension` is `1099`.

## Gotchas

- POST uses string `"true"` for `enabled`.
- A create response alone is not proof. List the domain after the write.
- Delete the created UUID so the next run starts clean. Keep the evidence files.
