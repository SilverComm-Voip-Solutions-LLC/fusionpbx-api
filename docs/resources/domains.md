# Domains

A domain is one tenant on the PBX. Extensions, users, and phone numbers belong to a domain. Domain settings override the global defaults for that tenant. [Settings](settings.md) shows those rows.

Permissions are `domain_view`, `domain_add`, `domain_edit`, and `domain_delete`.

## List domains

```text
GET /app/api/7/domains?key=YOUR_API_KEY
```

A user with `domain_view` sees every domain. The rows are in the `domains` array. Each row has `domain_uuid` and `domain_name`.

## Create a domain

```bash
curl -X POST "https://pbx.example.com/app/api/7/domains?key=YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "domains": [
      {
        "domain_uuid": "DOMAIN_UUID",
        "domain_name": "customer.example.com",
        "domain_enabled": "true",
        "domain_description": "Customer"
      }
    ]
  }'
```

Creating the domain does not create its dialplans. Call upgrade next.

## Add the default dialplans

```text
GET /app/api/7/upgrade?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

Upgrade copies the shared dialplan templates onto the new domain. It replaces `${domain_name}` in those templates with the domain name.

If the domain already has dialplans, upgrade leaves them in place.

## Delete a domain

```text
DELETE /app/api/7/domains/DOMAIN_UUID?key=YOUR_API_KEY
```

Delete the domain only after you have removed the rows that belong to it.
