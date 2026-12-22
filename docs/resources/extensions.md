# Extensions

`GET /app/api/7/extensions` lists extensions for a domain.

`GET /app/api/7/extensions/{extension_uuid}` returns one extension as a one-item array.

`POST /app/api/7/extensions` inserts or updates rows. The body uses an `extensions` array. Include `extension_users` inside a row to write assignments.

`DELETE /app/api/7/extensions/{extension_uuid}` removes the extension.

Required permissions are `extension_view`, `extension_add`, `extension_edit`, and `extension_delete`.
