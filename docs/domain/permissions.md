# Give a customer a key

A customer key is an ordinary FusionPBX user key. The user belongs to the customer's domain. The group on that user decides which calls work.

Do this in the FusionPBX web interface. The API does not issue a separate customer token.

## Create the user

1. Sign in as a user who can edit users in that domain.
2. Open Accounts, then Users.
3. Add a user in the customer's domain.
4. Assign a group that has the table permissions below.
5. Leave `domain_view`, `domain_add`, `domain_edit`, and `domain_delete` off that group.
6. Leave the PBX-wide permissions in [What a domain key cannot do](limits.md) off that group.
7. Generate an API key and save the user.
8. Give the customer the key, the PBX host name, and the domain name.

The default FusionPBX `admin` group is a domain administrator group. It does not include `domain_view`. Confirm the group on your PBX before you reuse it. A custom group is safer when the customer should change only some tables.

Assign each permission with `permission_assigned` set to `true`. The API ignores a permission row that is not assigned.

## Permissions a domain administrator usually needs

Grant view, add, edit, and delete for each table the customer will change. A read-only integration needs only the view permission.

| Work | Permissions |
| --- | --- |
| Extensions | `extension_view`, `extension_add`, `extension_edit`, `extension_delete` |
| Users in the domain | `user_view`, `user_add`, `user_edit`, `user_delete` |
| Devices and lines | `device_view`, `device_add`, `device_edit`, `device_delete` |
| Provision or reboot a phone | `device_provision`, `device_reboot` |
| Voicemail boxes | `voicemail_view`, `voicemail_add`, `voicemail_edit`, `voicemail_delete` |
| Inbound numbers | `destination_view`, `destination_add`, `destination_edit`, `destination_delete` |
| Dialplans | `dialplan_view`, `dialplan_add`, `dialplan_edit`, `dialplan_delete` |
| Time conditions | `time_condition_view`, `time_condition_add`, `time_condition_edit`, `time_condition_delete` |
| IVR menus | `ivr_menu_view`, `ivr_menu_add`, `ivr_menu_edit`, `ivr_menu_delete` |
| Ring groups | `ring_group_view`, `ring_group_add`, `ring_group_edit`, `ring_group_delete` |
| Call flows | `call_flow_view`, `call_flow_add`, `call_flow_edit`, `call_flow_delete` |
| Call history for the domain | `xml_cdr_view`, `xml_cdr_domain` |
| Call recordings | `call_recording_view`, `call_recording`, `xml_cdr_recording_download` |
| IVR sound files | `recording_view`, and the matching add, edit, and delete permissions when they upload sounds |
| Voicemail messages | `voicemail_message_view` |
| Faxes | `fax_view`, `fax_file_view`, `fax_queue_view`, `fax_queue_add`, `get_fax` |
| Registered phones | `registration_domain` |
| Active calls | `call_active_view` |
| Hang up a call | `call_active_hangup` |
| Place a call | `originate` |
| Read SMS | `message_view` |
| Send SMS | `message_add` |
| Webhooks for the domain | `api_event_view`, `api_event_add`, `api_event_edit`, `api_event_delete`, and the matching `api_event_header_*` permissions |
| Destination list | `get_destinations` |
| New row IDs | `uuid` |

Add conference, call center, and fax permissions only when that customer uses those features.

A key with `xml_cdr_view` and without `xml_cdr_domain` sees calls for the extensions assigned to that user. Give `xml_cdr_domain` to a domain administrator who should see every call in the domain.

`originate` places a real call. Grant it only when the customer asked for click to call.

## Permissions to withhold

Do not assign these to a customer group:

- `domain_view`, `domain_select`, `domain_add`, `domain_edit`, `domain_delete`
- `upgrade`, `upgrade_schema`
- `reloadxml`, `reloadacl`, `sofia_profile_rescan`
- `cache_flush`, `memcache_flush`
- `call_active_all`, `registration_all`, `xml_cdr_all`
- `uuid_transfer`
- `gateway`
- `callcenter_config`
- `theme`
- `default_setting_view`, `default_setting_add`, `default_setting_edit`, `default_setting_delete`
- `domain_setting_view`, `domain_setting_add`, `domain_setting_edit`, `domain_setting_delete`
- `api_key`
- any permission that ends in `_all`

## Several domains

Create one user in each domain. Give the customer one key per domain. Their program chooses the key for the domain it is changing.

Do not put one user in `superadmin`, and do not grant `domain_view`, to cover several customer domains. `domain_view` opens another named domain. An `_all` permission opens every domain on the PBX.

## Check the key

List extensions with no `domain_uuid`:

```bash
curl "https://pbx.example.com/app/api/7/extensions?key=CUSTOMER_API_KEY"
```

The rows should belong to the customer's domain. A call to another domain should fail:

```bash
curl "https://pbx.example.com/app/api/7/extensions?key=CUSTOMER_API_KEY&domain_uuid=OTHER_DOMAIN_UUID"
```

That call should return HTTP 403.
