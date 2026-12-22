# What a domain key cannot do

A domain key is limited by the user, the group, and the call. Table reads stay in the key user's domain when the user lacks `domain_view`. Several other calls do not have that boundary yet.

## Domain boundary on table calls

For a user without `domain_view`:

- A list with no `domain_uuid` returns the key user's domain.
- A list with another domain's UUID returns HTTP 403.
- `domain_uuid=all` returns HTTP 403.
- A read or delete by UUID looks only in the key user's domain.
- A write stays in the key user's domain unless the user has `domain_add` or `domain_edit`.

The `domains` table is different. Listing domains needs `domain_view`. A domain key does not need that list. The key already belongs to the domain.

## Calls that affect the whole PBX

Withhold these permissions from a customer group. The command runs against the switch or the cache for every domain.

| Call | What it does |
| --- | --- |
| `reloadxml` | Reloads FreeSWITCH XML for the PBX. |
| `reloadacl` | Reloads access control lists. |
| `sofia_profile_rescan` | Rescans a SIP profile. |
| `cache_flush` | Deletes the FusionPBX file cache. |
| `memcache_flush` | Clears the cache. |
| `upgrade` with no `domain_uuid` | Seeds dialplans for every domain. |
| `upgrade?action=schema` | Checks the database. |
| `gateway` | Starts or stops a gateway on a SIP profile. |
| `theme` | Returns global theme settings. |

A customer does not create domains, and does not run upgrade. The PBX operator does that.

## Live calls with no domain filter

These calls check a permission. They do not limit the switch result to the key user's domain.

| Call | What the caller can see or change |
| --- | --- |
| `show_calls` | Active calls on the PBX. |
| `show_channels` | Active channels on the PBX. |
| `uuid_transfer` | A live call, named by call UUID. |
| `uuid_kill` | A live call, named by call UUID. |
| `conference` | Live conferences on the PBX. |
| `callcenter_config` | Live call center agents and queues. |
| `originate` | A new call from the extension named in the URL. |

## Domain checks that are incomplete

These calls are meant for domain work. The current code does not reject a foreign `domain_uuid` when the key lacks `domain_view`:

- `show_extensions`
- `get_destinations`

Leave those two permissions off a customer key. A customer can list `extensions` and the routing tables directly. Those table lists do enforce the domain.

`show_registrations` filters by the domain name. A key without `domain_view` still receives HTTP 403 when it asks for another domain or for `domain_uuid=all`.

## Official actions this API does not offer yet

A domain customer would use several of these. They are not implemented:

| Action | What a customer would use it for |
| --- | --- |
| `recent_calls` | Recent calls for the domain or an extension. |
| `missed_calls` | Missed calls. |
| `new_messages` | New voicemail. |
| `extension_summary` | A short status for extensions. |
| `device_provision` | Tell phones to fetch a new config. |
| `device_reboot` | Reboot a registered phone. |
| `hangup` | Hang up a call. |
| `get_call_uuid` | Find the live call UUID for an extension. |
| `uuid_record` | Start or stop recording on a live call. |
| `registrations` | Registered phones. `show_registrations` covers this today. |
| `fax_queue` plugin | Fax queue actions. The `fax_queue` table URL works. |
| `get_call_centers` | Call center status. |
| `show_call_activity` | Current call activity. |
| `get_permissions` | Permissions on the key. |
| `get_user_uuid` | The user UUID for the key. |

These official actions are for the PBX operator, not for a domain customer: `valid_password`, and `token`.

## Features with no API action

The FusionPBX web interface can also do these jobs. Neither the official API nor this API exposes them as a customer call:

- Generate the phone provisioning file.
- Operator panel barge, whisper, eavesdrop, and intercept.
- System status and logs.
- Backup and restore.
- FreeSWITCH module control.
- Send queued email.

## Call history is domain-wide

`xml_cdr_view` returns every call leg in the key user's domain. It does not limit a regular user to the extensions assigned to that user. Use that permission for a domain administrator key.
