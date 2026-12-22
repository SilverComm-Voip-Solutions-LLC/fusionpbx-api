# Your first request

This page lists, creates, changes, and deletes one extension. You need an API key and a domain UUID. [Authentication](auth.md) explains the key.

Use your own host, key, and domain UUID in place of the examples.

## List extensions

```bash
curl "https://pbx.example.com/app/api/7/extensions?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID"
```

The response is an object. Read the rows from the `extensions` array.

A list call returns the API user's own domain when you omit `domain_uuid`. Pass `domain_uuid` when you mean a specific domain.

## Read one extension

Put the extension UUID in the path.

```bash
curl "https://pbx.example.com/app/api/7/extensions/EXTENSION_UUID?key=YOUR_API_KEY"
```

A single-row read returns a JSON array with one object. Related rows, such as assigned users, sit inside that object.

## Create an extension

Send `POST` with a JSON body. The body is an object whose key is the table name. The value is an array of rows.

```bash
curl -X POST "https://pbx.example.com/app/api/7/extensions?key=YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "extensions": [
      {
        "extension_uuid": "7c2e1d0a-4b8f-4c3a-9e21-0a1b2c3d4e5f",
        "domain_uuid": "DOMAIN_UUID",
        "extension": "1001",
        "password": "choose-a-sip-password",
        "user_context": "pbx.example.com",
        "enabled": "true"
      }
    ]
  }'
```

Create the UUID yourself before you send the request. The API stores the row under that UUID.

Send boolean fields as the strings `"true"` and `"false"`. The API also accepts JSON `true` and `false`.

## Change an extension

Send `POST` again with the same `extension_uuid`. Include the fields you want to change. The API updates the existing row.

You can also put the UUID in the URL:

```text
POST /app/api/7/extensions/EXTENSION_UUID
```

## Delete an extension

```bash
curl -X DELETE "https://pbx.example.com/app/api/7/extensions/EXTENSION_UUID?key=YOUR_API_KEY"
```

A successful delete returns HTTP 200.

## What the errors look like

| Status | Meaning |
| --- | --- |
| 401 | The API key is missing or unknown. |
| 403 | The user lacks a permission. The message names that permission. |
| 404 | The row or table was not found. |

Error bodies look like this:

```json
{"code": "401", "message": "Unauthorized"}
```
