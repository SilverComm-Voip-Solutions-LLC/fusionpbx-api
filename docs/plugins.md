# Plugins

Plugin paths sit under `/app/api/7/` and use GET.

| Path | Permission | Result |
| --- | --- | --- |
| `cache_flush` | `cache_flush` | Clears the file cache. |
| `memcache_flush` | `memcache_flush` | Clears the cache. |
| `reloadxml` | `reloadxml` | Asks FreeSWITCH to reload XML. |
| `reloadacl` | `reloadacl` | Asks FreeSWITCH to reload ACLs. |
| `sofia_profile_rescan` | `sofia_profile_rescan` | Rescans a SIP profile. `profile` defaults to `internal`. |
| `show_registrations` | `show_registrations` | Current SIP registrations for `domain_uuid`, or the API user's domain. |
| `show_calls` | `show_calls` | Active calls. |
| `show_channels` | `show_channels` | Active channels. |
| `show_extensions` | `show_extensions` | Extensions for the API user's domain. |
| `upgrade` | `upgrade` | Seeds default dialplans. `action=schema` checks the database. |
| `uuid` | `uuid` | New UUID. |
| `uuid_transfer` | `uuid_transfer` | Transfers the call named by `uuid` to `destination`. |
| `uuid_kill` | `uuid_kill` | Ends the call named by `uuid`. |
| `md5` | `md5` | MD5 of `string`. |
| `theme` | `theme` | Theme values from default settings. |
| `device_templates` | `device_templates` | Provisioning template names. |
| `api_key` | `api_key` | Returns the API key for `username` and `password`. |
| `originate` | `originate` | Places a call from `extension` or `source` to `destination`. |
| `get_destinations` | `get_destinations` | Dial destinations. `type=ivr` or `type=dialplan` narrows the list. |
| `get_fax` | `get_fax` | Fax file for `uuid`, base64 encoded. |
| `get_recording` | `get_recording` | Recording file for `uuid`, base64 encoded. |
| `get_voicemail` | `get_voicemail` | Voicemail file for `uuid`, base64 encoded. |
| `call_recording` | `call_recording` | Call recording for `uuid`. `type=base64` returns base64. The default is the binary file. |
| `gateway` | `gateway` | Starts or stops a gateway. `action` is `start` or `stop`. `profile` defaults to `external`. |
| `conference` | `conference_view` | Lists or controls a live conference. |
| `callcenter_config` | `callcenter_config` | Runs a mod_callcenter command. |

Successful plugin calls that change switch state return `[{"name":"...","message":"OK","code":"200"}]`.

`api_key` accepts `username` and `password` without an API key. Add `domain_name` when the same username exists in more than one domain.

Upgrade URLs:

- `/app/api/7/upgrade` seeds dialplans for every domain.
- `/app/api/7/upgrade?domain_uuid=` seeds one domain.
- `/app/api/7/upgrade?action=dialplans&domain_uuid=` seeds one domain.
- `/app/api/7/upgrade?action=schema` requires `upgrade_schema`.
