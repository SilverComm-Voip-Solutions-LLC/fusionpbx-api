# Query parameters

| Parameter | Use |
| --- | --- |
| `domain_uuid` | Limit rows to one domain. Use `all` to read every domain. |
| `fields` | Comma-separated column list, or repeated `fields[]` values. |
| `limit` | Maximum row count. |
| `offset` | Skip this many rows. |
| `order_by` | Column name, optional `asc` or `desc`. |
| `column[]` | Two values form an inclusive range. |
| any column | A column name filters rows to that value. |

Without `domain_uuid`, list calls use the API user's domain.

Reading another domain requires `domain_view`. `domain_uuid=all` requires `domain_view` or the table's `_all` permission, such as `user_all`.

Without `domain_add` or `domain_edit`, a write ignores a `domain_uuid` that differs from the API user's domain.

A single-record GET returns a JSON array. Related rows are nested in that object.

POST inserts a row when the UUID is new and updates it when the UUID already exists. One request can include several tables.
