# Plugins

A plugin is a URL that does an action. It does not list a database table. Call a plugin with `GET`.

Most plugins that change the switch return this body:

```json
[{"name": "reloadxml", "message": "OK", "code": "200"}]
```

Each plugin needs its own permission. The permission name matches the plugin name unless the page says otherwise.

## Reload and cache

Use these after you change dialplans, SIP profiles, or ACLs.

| What you want | URL |
| --- | --- |
| Clear the file cache | `/app/api/7/cache_flush?key=YOUR_API_KEY` |
| Clear the cache | `/app/api/7/memcache_flush?key=YOUR_API_KEY` |
| Reload FreeSWITCH XML | `/app/api/7/reloadxml?key=YOUR_API_KEY` |
| Reload ACLs | `/app/api/7/reloadacl?key=YOUR_API_KEY` |
| Rescan a SIP profile | `/app/api/7/sofia_profile_rescan?key=YOUR_API_KEY&profile=external` |

`profile` defaults to `internal`. Use `external` after you add or change a gateway.

The API also clears the related cache entries when you write extensions, destinations, dialplans, IVR menus, or ring groups.

## See live calls and registrations

```text
GET /app/api/7/show_registrations?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
GET /app/api/7/show_calls?key=YOUR_API_KEY
GET /app/api/7/show_channels?key=YOUR_API_KEY
GET /app/api/7/show_extensions?key=YOUR_API_KEY
```

`show_registrations` returns the phones that are currently registered. Each row includes `sip-auth-user`, `network-ip`, and `network-port`. If you omit `domain_uuid`, the API uses the API user's domain.

`show_extensions` returns the extension rows for the API user's domain.

## Prepare a new domain

After you create a domain, seed its default dialplans:

```text
GET /app/api/7/upgrade?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

These calls need the `upgrade` permission. Seeding dialplans also needs `dialplan_edit`.

| URL | What it does |
| --- | --- |
| `/app/api/7/upgrade` | Seeds dialplans for every domain. |
| `/app/api/7/upgrade?domain_uuid=DOMAIN_UUID` | Seeds dialplans for one domain. |
| `/app/api/7/upgrade?action=dialplans&domain_uuid=DOMAIN_UUID` | Seeds dialplans for one domain. |
| `/app/api/7/upgrade?action=schema` | Checks that the database answers. This call also needs `upgrade_schema`. |

## Control a live call

```text
GET /app/api/7/uuid_transfer?key=YOUR_API_KEY&uuid=CALL_UUID&destination=1003
GET /app/api/7/uuid_kill?key=YOUR_API_KEY&uuid=CALL_UUID
GET /app/api/7/originate?key=YOUR_API_KEY&extension=1007&destination=1004&auto_answer=true
```

`uuid_transfer` sends the call to `destination`. `uuid_kill` hangs the call up. `originate` places a new call from `extension` to `destination`. You can send `source` in place of `extension`.

## Start or stop a gateway

```text
GET /app/api/7/gateway?key=YOUR_API_KEY&name=GATEWAY_UUID&action=start&profile=external
```

`name` is the gateway UUID. `action` is `start` or `stop`. `profile` defaults to `external`.

## Look up small values

```text
GET /app/api/7/uuid?key=YOUR_API_KEY
GET /app/api/7/md5?key=YOUR_API_KEY&string=hello
GET /app/api/7/theme?key=YOUR_API_KEY
GET /app/api/7/device_templates?key=YOUR_API_KEY
GET /app/api/7/get_destinations?key=YOUR_API_KEY
```

`uuid` returns a new UUID. `md5` returns the MD5 hash of `string`. `theme` returns the theme default settings. `device_templates` returns the provisioning template names.

`get_destinations` returns extensions, IVR menus, ring groups, call flows, and conferences that a call can reach. Add `type=ivr` to return IVR menus. Add `type=dialplan` to leave IVR menus out.

[Authentication](auth.md) describes `api_key`.

## Download a file

```text
GET /app/api/7/get_fax?key=YOUR_API_KEY&uuid=FAX_FILE_UUID
GET /app/api/7/call_recording?key=YOUR_API_KEY&uuid=XML_CDR_UUID&type=base64
```

`get_fax`, `get_recording`, and `get_voicemail` return the file as base64. Prefer the table URLs in [Audio files](resources/media.md) for recordings and voicemail.

`call_recording` returns the binary file by default. Add `type=base64` to receive base64 instead.

## Conferences and call centers

Live conference control is `GET /app/api/7/conference`. The permission is `conference_view`. [Conferences](resources/conferences.md) lists the actions.

Live call center control is `GET /app/api/7/callcenter_config`. [Call centers](resources/call_centers.md) shows the parameters.
