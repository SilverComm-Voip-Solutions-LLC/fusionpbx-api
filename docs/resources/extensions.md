# Extensions

An extension is a phone line inside a domain. The SIP password, caller ID, and call forwarding settings live on this row.

Permissions are `extension_view`, `extension_add`, `extension_edit`, and `extension_delete`.

## List extensions

```text
GET /app/api/7/extensions?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

The rows are in the `extensions` array.

## Read one extension

```text
GET /app/api/7/extensions/EXTENSION_UUID?key=YOUR_API_KEY
```

The response is an array with one object. Assigned users are in `extension_users`.

## Create or update an extension

```bash
curl -X POST "https://pbx.example.com/app/api/7/extensions?key=YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "extensions": [
      {
        "extension_uuid": "EXTENSION_UUID",
        "domain_uuid": "DOMAIN_UUID",
        "extension": "1001",
        "password": "choose-a-sip-password",
        "user_context": "pbx.example.com",
        "effective_caller_id_name": "Alex Rivera",
        "effective_caller_id_number": "1001",
        "enabled": "true",
        "extension_users": []
      }
    ]
  }'
```

Send the same `extension_uuid` again to update the row. Put assigned users in `extension_users` when you want to write those rows in the same request.

To record calls for the extension, set `user_record` to `all`, `inbound`, `outbound`, or `local`. An empty value turns recording off.

## Delete an extension

```text
DELETE /app/api/7/extensions/EXTENSION_UUID?key=YOUR_API_KEY
```

A write clears the dialplan and directory cache for that extension.
