# Read the destination catalog

The destination catalog lets a client fill the application dropdown and the matching-object dropdown from one `get_destinations` call.

## Sub-features

- `catalog-legacy` keeps the short `destinations` list.
- `catalog-groups` returns grouped items with FusionPBX action strings.
- `catalog-ivr` changes those action strings when `select=ivr`.

## How to get to it (user POV)

- `GET /app/api/7/get_destinations`
- `GET /app/api/7/get_destinations?select=ivr`
- `GET /app/api/7/get_destinations?group=ring_groups`

## Driving it with control-fusionpbx-api

Preconditions:

- Doctor reports healthy.
- The domain already exists.

- **Create.** POST an enabled ring group in the seed domain.
- **Proof.** GET `get_destinations` and confirm the short list still exists, the ring group appears under `groups`, and `action` is `transfer:EXTENSION XML verify.local`. GET again with `select=ivr` and confirm the action starts with `menu-exec-app:`.
- **Cleanup.** DELETE the ring group.

## Gotchas

- `type=ivr` still filters only the short `destinations` list.
- The catalog omits disabled rows and empty groups.
- Saving still uses the existing table writes. Split `action` on the first colon.
