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

`profile` defaults to `internal`. The value must be a SIP profile name. Use `external` after you add or change a gateway.

The API also clears the related cache entries when you write extensions, destinations, dialplans, IVR menus, ring groups, default settings, or domain settings.

## See live calls and registrations

```text
GET /app/api/7/show_registrations?key=YOUR_API_KEY
GET /app/api/7/show_calls?key=YOUR_API_KEY
GET /app/api/7/show_channels?key=YOUR_API_KEY
GET /app/api/7/show_extensions?key=YOUR_API_KEY
```

`show_registrations` returns the phones that are currently registered. Each row includes `sip-auth-user`, `network-ip`, and `network-port`. If you omit `domain_uuid`, the API uses the API user's domain. The permission is `registration_domain`. `show_registrations` still works for an older group. `domain_uuid=all` needs `registration_all`.

`registrations` is the same call as `show_registrations`.

`show_calls` returns active calls. `show_channels` returns active channels. Both need `call_active_view`. A key without `call_active_all` sees the API user's domain. Pass `domain_uuid` to choose one domain. Pass `domain_uuid=all` with `call_active_all` to see every domain.

`show_extensions` returns the extension rows for the API user's domain, without the SIP password. A foreign `domain_uuid` needs `domain_view`.

## Provision or reboot a phone

```text
GET /app/api/7/device_provision?key=YOUR_API_KEY&device_uuid=DEVICE_UUID
GET /app/api/7/device_reboot?key=YOUR_API_KEY&mac=001122334455
```

You can name the phone with `device_uuid`, `uuid`, `mac`, `device_mac_address`, `device_address`, or `extension`.

`device_provision` asks the registered phone to fetch its config again. The switch command is `event_notify` with `check_sync`.

`device_reboot` reboots a registered phone. The phone must be registered, because the command needs the phone address.

Both calls stay in the allowed domain. The permissions are `device_provision` and `device_reboot`.

## Prepare a new domain

After you create a domain, seed its default dialplans:

```text
GET /app/api/7/upgrade?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

These calls need the `upgrade` permission. Seeding dialplans also needs `dialplan_edit`. Seeding adds only the default dialplans a domain is missing and leaves existing dialplans unchanged. [Domains](resources/domains.md) describes where the defaults come from.

| URL | What it does |
| --- | --- |
| `/app/api/7/upgrade` | Seeds dialplans for the API user's domain. A key with `domain_view` seeds every domain. |
| `/app/api/7/upgrade?domain_uuid=DOMAIN_UUID` | Seeds dialplans for one domain. |
| `/app/api/7/upgrade?domain_uuid=all` | Seeds every domain. This needs `domain_view`. |
| `/app/api/7/upgrade?action=dialplans&domain_uuid=DOMAIN_UUID` | Seeds dialplans for one domain. |
| `/app/api/7/upgrade?action=schema` | Checks that the database answers. This call also needs `upgrade_schema`. |

## Send an SMS

```text
GET /app/api/7/message_send?key=YOUR_API_KEY&message_from=15551212&message_to=15559876&message_text=Hello
```

`message_from` must be an enabled destination in the target domain that has an SMS provider. The API queues an outbound row in `v_message_queue`. The FusionPBX `message_queue` service sends that row to the provider.

`from`, `to`, and `text` are accepted as shorter names for the same values. The permission is `message_add`.

Leave `domain_uuid` off the URL to send from the key user's domain. A key with `domain_view` can send from another domain by passing `domain_uuid`.

The queued hostname must match the hostname used by `message_queue`. Set `FUSIONPBX_API_MESSAGE_HOSTNAME` when the API host name differs.

List stored messages with `GET /app/api/7/messages`. That list needs `message_view`.

## Place, move, and end a call

```text
GET /app/api/7/originate?key=YOUR_API_KEY&extension=1007&destination=1004&auto_answer=true
GET /app/api/7/uuid_transfer?key=YOUR_API_KEY&uuid=CALL_UUID&destination=1003
GET /app/api/7/hangup?key=YOUR_API_KEY&uuid=CALL_UUID
GET /app/api/7/uuid_kill?key=YOUR_API_KEY&uuid=CALL_UUID
```

`originate` rings `extension` in the allowed domain, then connects that call to `destination`. You can send `source` in place of `extension`. The dial string is `user/EXTENSION@DOMAIN`. This places a real call.

`uuid_transfer` sends the call to `destination`.

`hangup` ends the call. `uuid_kill` does the same thing. Both need `call_active_hangup`. The names `hangup` and `uuid_kill` still work as permissions. The call UUID must belong to the allowed domain unless the key has `call_active_all`.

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
GET /app/api/7/get_settings?key=YOUR_API_KEY
```

`uuid` returns a new UUID. `md5` returns the MD5 hash of `string`. `theme` returns the theme default settings. `device_templates` returns the provisioning template names.

`get_destinations` returns extensions, IVR menus, ring groups, call flows, and conferences that a call can reach. Add `type=ivr` to return IVR menus. Add `type=dialplan` to leave IVR menus out. The same response includes `groups` for a two-dropdown routing form. [Destination catalog](resources/destination_catalog.md) shows `select`, `group`, and the action string to save. The domain is the API user's domain unless the key has `domain_view`.

`get_settings` returns the resolved settings for a domain. Default settings apply first, then domain settings replace matching category and subcategory values. [Settings](resources/settings.md) shows how to read and change the global rows and the domain overrides.

[Authentication](auth.md) describes `api_key`.

## Download a file

```text
GET /app/api/7/get_fax?key=YOUR_API_KEY&uuid=FAX_FILE_UUID
GET /app/api/7/call_recording?key=YOUR_API_KEY&uuid=XML_CDR_UUID&type=base64
```

`get_fax`, `get_recording`, and `get_voicemail` return the file as base64. Prefer the table URLs in [Audio files](resources/media.md) for recordings and voicemail.

`call_recording` returns the binary file by default. Add `type=base64` to receive base64 instead. The permission is `xml_cdr_recording_download` or `call_recording`. The file must be inside the recordings directory.

## Conferences and call centers

Live conference control is `GET /app/api/7/conference`. Listing needs `conference_interactive_view`. Kick needs `conference_interactive_kick`. Mute needs `conference_interactive_mute`. [Conferences](resources/conferences.md) lists the actions.

A domain key can control a conference whose name ends with that domain, or a saved conference in that domain.

Live call center control is `GET /app/api/7/callcenter_config`. A domain key must name a queue or agent that ends with `@` and the domain name. [Call centers](resources/call_centers.md) shows the parameters.

## Webhook rows

Webhook subscriptions are table rows. [Webhooks](webhooks.md) shows `api_events` and `api_event_headers`.
