# What a domain key cannot do

A domain key is limited by the user, the group, and the call. Table reads and writes stay in the key user's domain when the user lacks `domain_view`.

## Domain boundary on table calls

For a user without `domain_view`:

- A list with no `domain_uuid` returns the key user's domain.
- A list with another domain's UUID returns HTTP 403.
- `domain_uuid=all` returns HTTP 403 unless the key has the table permission that ends in `_all`.
- A read or delete by UUID looks only in the key user's domain.
- A write that names another domain returns HTTP 403.
- A `POST` that reuses another domain's row UUID returns HTTP 404.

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
| `upgrade` with `domain_view` and no `domain_uuid` | Seeds dialplans for every domain. |
| `upgrade?action=schema` | Checks the database. |
| `gateway` | Starts or stops a gateway on a SIP profile. |
| `theme` | Returns global theme settings. |
| `default_settings` | Changes a default that applies to every domain. |

A customer does not create domains, and does not run upgrade. The PBX operator does that.

## Calls that stay in the domain

These calls now filter to the key user's domain:

| Call | What the domain key can see or change |
| --- | --- |
| `show_calls` | Active calls in the domain. |
| `show_channels` | Active channels in the domain. |
| `hangup` | A live call in the domain. |
| `uuid_kill` | The same hangup, under the older name. |
| `originate` | A new call from an extension in the domain. |
| `device_provision` | A phone in the domain. |
| `device_reboot` | A registered phone in the domain. |
| `show_extensions` | Extensions in the domain, without SIP passwords. |
| `get_destinations` | Destinations in the domain. |
| `get_settings` | Resolved settings for the domain. |
| `domain_settings` | Domain setting rows in the domain. |
| `api_events` | Webhook rows in the domain. |

`uuid_transfer` still needs the operator permission `uuid_transfer`. Grant it only when the customer should move a live call.

## Official actions this API does not offer yet

A domain customer would use several of these. They are not implemented:

| Action | What a customer would use it for |
| --- | --- |
| `recent_calls` | Recent calls for the domain or an extension. |
| `missed_calls` | Missed calls. |
| `new_messages` | New voicemail. |
| `extension_summary` | A short status for extensions. |
| `get_call_uuid` | Find the live call UUID for an extension. |
| `uuid_record` | Start or stop recording on a live call. |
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

## Call history follows the FusionPBX user rule

`xml_cdr_view` without `xml_cdr_domain` returns calls for the extensions assigned to the key user. An empty assignment returns no calls.

Give `xml_cdr_domain` to a domain administrator key that should see every call in the domain.
