# Manage settings

Settings lets a client read and change FusionPBX default settings for every domain, and domain settings for one domain.

## Sub-features

- `settings-global` creates, lists, updates, and deletes a `default_settings` row.
- `settings-domain` creates and deletes a `domain_settings` override in the seed domain.
- `settings-resolved` reads `get_settings` before and after the domain override.

## How to get to it (user POV)

- `GET/POST /app/api/7/default_settings`
- `GET/POST /app/api/7/domain_settings`
- `GET /app/api/7/get_settings`

## Driving it with control-fusionpbx-api

Preconditions:

- Doctor reports healthy.
- The seed key is a superadmin.

- **Create default.** POST a unique `verify` category default.
- **Proof.** GET `get_settings?category=verify` and confirm the default value.
- **Override.** POST a domain setting with the same category and subcategory.
- **Proof.** GET `get_settings?category=verify` and confirm the domain value. GET the stored domain setting row.
- **Cleanup.** DELETE the domain setting and the default setting.

## Gotchas

- `default_settings` is global. `domain_uuid` does not filter that list.
- `default_setting_name` is the value type, such as `text`. The stored value is `default_setting_value`.
- A domain key needs the matching `domain_setting_*` permissions. Keep `default_setting_*` off that key.
