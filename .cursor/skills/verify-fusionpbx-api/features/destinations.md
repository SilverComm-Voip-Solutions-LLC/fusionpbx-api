# Route a destination

Route a destination lets a client write an inbound number and its dialplan in one POST.

## Sub-features

- `dest-create` writes `v_destinations` and `v_dialplans`.
- `dest-list` returns the destination for `domain_uuid=all` or one domain.
- `dest-delete` removes the destination UUID.

## How to get to it (user POV)

- `POST /app/api/7/destinations` with `destinations` and `dialplans` arrays.
- `GET /app/api/7/destinations?domain_uuid=...`
- `DELETE /app/api/7/destinations/{destination_uuid}`

## Driving it with control-fusionpbx-api

Preconditions:

- Doctor reports healthy.
- The domain already exists.

- **Create.** POST both arrays with the same `dialplan_uuid`.
- **Proof.** GET the domain destinations and confirm `destination_number`. GET dialplans and confirm `dialplan_xml`.

## Gotchas

- `destination_type_voice` and related flags are the string `"1"`, not JSON `true`.
- `GET /destinations` without `domain_uuid` returns the API user's domain only. Use `domain_uuid=all` for an instance-wide scan.
