# Your first domain request

This page lists, creates, and deletes one extension with a domain key. You do not pass `domain_uuid`. The API uses the domain of the user who owns the key.

You need a key from [Give a customer a key](permissions.md). Replace the host and key in each command.

## List extensions

```bash
curl "https://pbx.example.com/app/api/7/extensions?key=YOUR_API_KEY"
```

You should get a JSON object. The `extensions` array holds the extensions in that user's domain.

```json
{
  "extensions": [
    {
      "extension": "1001",
      "enabled": "true"
    }
  ]
}
```

If the key is missing or wrong, the API returns HTTP 401. If the user lacks `extension_view`, the API returns HTTP 403.

## Create an extension

Create a UUID before you send the request. Set `user_context` to the domain name.

```bash
curl -X POST "https://pbx.example.com/app/api/7/extensions?key=YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "extensions": [
      {
        "extension_uuid": "7c2e1d0a-4b8f-4c3a-9e21-0a1b2c3d4e5f",
        "extension": "1001",
        "password": "choose-a-sip-password",
        "user_context": "customer.example.com",
        "enabled": "true"
      }
    ]
  }'
```

The API stores the row in the key user's domain. If the body includes another domain's `domain_uuid`, and the user lacks `domain_add` and `domain_edit`, the API ignores that value and writes the row in the key user's domain.

Send the same `extension_uuid` again to change the row.

## Read the extension you created

```bash
curl "https://pbx.example.com/app/api/7/extensions/7c2e1d0a-4b8f-4c3a-9e21-0a1b2c3d4e5f?key=YOUR_API_KEY"
```

The response is an array with one object. Assigned users sit in `extension_users`.

## Delete the extension

```bash
curl -X DELETE "https://pbx.example.com/app/api/7/extensions/7c2e1d0a-4b8f-4c3a-9e21-0a1b2c3d4e5f?key=YOUR_API_KEY"
```

A successful delete returns HTTP 200.

## Next

[People and phones](people-and-phones.md) covers users, devices, and voicemail. [Inbound routing](call-routing.md) covers phone numbers and menus.
