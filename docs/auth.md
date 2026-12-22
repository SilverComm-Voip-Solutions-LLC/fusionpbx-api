# Authentication

Every request needs an API key, except the call that looks up a key from a username and password.

## Get a key

1. Sign in to FusionPBX as an administrator.
2. Open the user that will call the API.
3. Generate an API key and save the user.
4. Give that user a group whose permissions match the calls you will make.

The key must be longer than 30 characters. Current FusionPBX installs use a 32-character key. A disabled user cannot authenticate.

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

The API uses the same group permissions as the FusionPBX web interface. A permission counts when `permission_assigned` is `true`, and the permission row is global or belongs to the user's domain.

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
| `domain_view` | Read or write one other domain named by `domain_uuid`. |
| `user_all` | Read users from every domain with `domain_uuid=all`. Other tables use the same `_all` pattern. |
| `xml_cdr_domain` | Read every call in the domain. Without it, `xml_cdr_view` returns the user's assigned extensions. |
| `call_active_all` | See active calls for every domain. |

`domain_add` and `domain_edit` apply to the `domains` table. They do not grant writes in another tenant.

If a write names another domain, and the key cannot use that domain, the API returns HTTP 403.

User reads omit password hashes. `api_key` is returned only when the caller has the `api_key` permission.

[Breaking changes](breaking-changes.md) lists the checks that older builds did not enforce.
