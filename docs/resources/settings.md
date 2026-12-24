# Settings

FusionPBX stores two setting tables.

- Default settings apply to every domain.
- Domain settings override those defaults for one domain.

A domain uses the default value until a domain setting with the same category and subcategory is enabled.

Permissions for the global rows are `default_setting_view`, `default_setting_add`, `default_setting_edit`, and `default_setting_delete`. FusionPBX grants those to `superadmin`.

Permissions for one domain are `domain_setting_view`, `domain_setting_add`, `domain_setting_edit`, and `domain_setting_delete`. FusionPBX grants those to `superadmin` as well. Assign them to a domain group when that key should change one domain.

## Read the value a domain uses

```text
GET /app/api/7/get_settings?key=YOUR_API_KEY
```

This call returns the resolved settings for the API user's domain. A domain setting replaces the default with the same category and subcategory. Parent domains apply before the current domain, up to three parents. Add `category=theme` to return one category. A foreign `domain_uuid` needs `domain_view`.

The permission is `default_setting_view` or `domain_setting_view`.

```json
{
  "domain_uuid": "DOMAIN_UUID",
  "domain_name": "pbx.example.com",
  "settings": {
    "theme": {
      "menu_style": "inline"
    },
    "destinations": {
      "select_mode": "dynamic"
    }
  }
}
```

A setting whose name is `array` returns a list. A setting whose name is `boolean` returns `true` or `false`.

## Read and change global defaults

List every default setting:

```text
GET /app/api/7/default_settings?key=YOUR_API_KEY
```

`default_settings` has no domain. `domain_uuid` does not filter this list.

Filter by category:

```text
GET /app/api/7/default_settings?key=YOUR_API_KEY&default_setting_category=destinations
```

Create or change a default setting:

```json
{
  "default_settings": [
    {
      "default_setting_uuid": "SETTING_UUID",
      "default_setting_category": "destinations",
      "default_setting_subcategory": "select_mode",
      "default_setting_name": "text",
      "default_setting_value": "dynamic",
      "default_setting_enabled": "true",
      "default_setting_description": "Options: default, dynamic"
    }
  ]
}
```

Send the same `default_setting_uuid` to update that row. Delete it with `DELETE /app/api/7/default_settings/SETTING_UUID`.

A change to a default setting applies to every domain that has no override.

## Read and change one domain

List the domain settings for the API user's domain:

```text
GET /app/api/7/domain_settings?key=YOUR_API_KEY
```

Leave `domain_uuid` off to stay in that domain. A key with `domain_view` can pass another domain. `domain_uuid=all` needs `domain_setting_all`.

Create or change a domain override:

```json
{
  "domain_settings": [
    {
      "domain_setting_uuid": "SETTING_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "domain_setting_category": "destinations",
      "domain_setting_subcategory": "select_mode",
      "domain_setting_name": "text",
      "domain_setting_value": "dynamic",
      "domain_setting_enabled": "true"
    }
  ]
}
```

Delete the override with `DELETE /app/api/7/domain_settings/SETTING_UUID`. The domain then uses the default setting again.

`default_setting_name` and `domain_setting_name` are the value type, such as `text`, `boolean`, or `array`. The stored value is `default_setting_value` or `domain_setting_value`.

After a write, this API clears the matching settings cache keys. FusionPBX can still hold settings in PHP APCu until that cache is cleared or the PHP process reloads.
