# Create a domain

Create a domain lets a client insert a FusionPBX domain and seed its default dialplans.

## Sub-features

- `domain-create` inserts `v_domains`.
- `domain-upgrade` adds the missing per-domain default dialplans from the XML templates.

## How to get to it (user POV)

- `POST /app/api/7/domains`
- `GET /app/api/7/upgrade?domain_uuid=...`

## Driving it with control-fusionpbx-api

Preconditions:

- Doctor reports healthy.
- The API was started with `FUSIONPBX_API_FUSIONPBX_DIR` pointing at a FusionPBX checkout, or `FUSIONPBX_API_DIALPLAN_TEMPLATE_DIR` pointing at a folder of dialplan templates.

- **Create.** POST a new `domain_uuid` and `domain_name`.
- **Upgrade.** GET `/app/api/7/upgrade?domain_uuid=<new>&key=...`.
- **Proof.** GET `/app/api/7/dialplans?domain_uuid=<new>` returns at least one row.

## Gotchas

- Upgrade leaves existing dialplans alone, so a second call adds nothing.
- A real PBX uses the templates installed under `/var/www/fusionpbx`.
