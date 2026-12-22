# Authentication

Every request needs an API key, except the call that looks up a key from a username and password.

## Get a key

1. Sign in to FusionPBX as an administrator.
2. Open the user that will call the API.
3. Generate an API key and save the user.
4. Give that user a group whose permissions match the calls you will make.

The key is a 32-character string on current FusionPBX installs.

## Send the key

Put the key in the query string:

```text
GET /app/api/7/extensions?key=YOUR_API_KEY
```

Or send it as a header:

```bash
curl -H "Authorization: Basic YOUR_API_KEY" \
  "https://pbx.example.com/app/api/7/extensions"
```

The header value is the key itself. It is not a username and password pair.

## Look up a key with a password

If you have the username and password, and you do not yet have the key, call `api_key`:

```bash
curl "https://pbx.example.com/app/api/7/api_key?username=admin&password=USER_PASSWORD&domain_name=pbx.example.com"
```

Add `domain_name` when the same username exists in more than one domain. The response includes the key in `result`.

## Permissions

The API uses the same group permissions as the FusionPBX web interface.

For a table, the permission name is the singular table name plus an action:

| Table in the URL | View | Add | Edit | Delete |
| --- | --- | --- | --- | --- |
| `extensions` | `extension_view` | `extension_add` | `extension_edit` | `extension_delete` |
| `domains` | `domain_view` | `domain_add` | `domain_edit` | `domain_delete` |
| `gateways` | `gateway_view` | `gateway_add` | `gateway_edit` | `gateway_delete` |

A plugin uses its own permission. `reloadxml` needs the `reloadxml` permission.

A user in the `superadmin` group passes every permission check.

## Domains and permissions

A normal API user reads and writes that user's own domain. [API for one domain](domain/index.md) shows how to issue that key and which calls it should make.

These permissions widen that:

| Permission | What it allows |
| --- | --- |
| `domain_view` | Read another domain, or read every domain with `domain_uuid=all`. |
| `domain_add` | Create rows in another domain. |
| `domain_edit` | Change rows in another domain. |
| `user_all` | Read users from every domain with `domain_uuid=all`. Other tables use the same `_all` pattern. |

If the user lacks `domain_add` and `domain_edit`, the API ignores a `domain_uuid` that points at another domain and writes the row in the user's own domain.
