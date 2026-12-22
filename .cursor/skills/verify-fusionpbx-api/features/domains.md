# Create a domain

Create a domain lets a client insert a FusionPBX domain and seed its default dialplans.

## Sub-features

- `domain-create` inserts `v_domains`.
- `domain-upgrade` copies null-domain dialplan templates onto the new domain.

## How to get to it (user POV)

- `POST /app/api/7/domains`
- `GET /app/api/7/upgrade?domain_uuid=...`

## Driving it with control-fusionpbx-api

Preconditions:

- Doctor reports healthy.
- A dialplan template with null `domain_uuid` exists in the seed.

- **Create.** POST a new `domain_uuid` and `domain_name`.
- **Upgrade.** GET `/app/api/7/upgrade?domain_uuid=<new>&key=...`.
- **Proof.** GET `/app/api/7/dialplans?domain_uuid=<new>` returns at least one row.

## Gotchas

- Upgrade returns 200 even when no template exists. Count dialplans after the call.
- The Docker seed has one template. A real PBX has its own defaults.
