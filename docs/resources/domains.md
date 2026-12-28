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

Upgrade adds the per-domain default dialplans that the domain does not have yet. It reads the XML templates in `/var/www/fusionpbx/*/*/resources/switch/conf/dialplan/` and skips the ones marked `global="true"`. It replaces `${domain_name}` in each template's context with the domain name.

A default dialplan counts as present when the domain already has a dialplan with the same `app_uuid`, or with the same name and context. Upgrade only inserts missing dialplans. Existing dialplans, including inbound routes for phone numbers, stay as they are. You can call upgrade again to fill in any default dialplans a domain is missing.

If the API cannot find those templates, upgrade returns 503. When the API runs without a FusionPBX install on the same host, set `FUSIONPBX_API_DIALPLAN_TEMPLATE_DIR` to a folder that holds the FusionPBX XML templates.

## Delete a domain

```text
DELETE /app/api/7/domains/DOMAIN_UUID?key=YOUR_API_KEY
```

Delete the domain only after you have removed the rows that belong to it.
