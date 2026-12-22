# People and phones

A domain key can manage the people, extensions, desk phones, and voicemail boxes in its own domain. Omit `domain_uuid`. The examples use `YOUR_API_KEY` for that domain key.

## Extensions

List extensions:

```text
GET /app/api/7/extensions?key=YOUR_API_KEY
```

Read one extension, including assigned users:

```text
GET /app/api/7/extensions/EXTENSION_UUID?key=YOUR_API_KEY
```

Create or update an extension with `POST /app/api/7/extensions`. Set `user_context` to the domain name. To record that extension's calls, set `user_record` to `all`, `inbound`, `outbound`, or `local`.

Useful fields on the same row:

- `effective_caller_id_name` and `effective_caller_id_number` for internal caller ID
- `outbound_caller_id_name` and `outbound_caller_id_number` for external caller ID
- `do_not_disturb` set to `"true"` or `"false"`
- `forward_all_enabled`, `forward_all_destination`
- `forward_busy_enabled`, `forward_busy_destination`
- `forward_no_answer_enabled`, `forward_no_answer_destination`
- `forward_user_not_registered_enabled`, `forward_user_not_registered_destination`

Delete an extension:

```text
DELETE /app/api/7/extensions/EXTENSION_UUID?key=YOUR_API_KEY
```

[Extensions](../resources/extensions.md) shows the full create body.

## Users

List the domain's FusionPBX logins:

```text
GET /app/api/7/users?key=YOUR_API_KEY
```

Create a user with `POST /app/api/7/users`. Send the password already hashed. Link the user to an extension through `extension_users`.

```json
{
  "extension_users": [
    {
      "extension_user_uuid": "LINK_UUID",
      "extension_uuid": "EXTENSION_UUID",
      "user_uuid": "USER_UUID"
    }
  ]
}
```

[Users](../resources/users.md) shows the user body. A domain key should not create users in another domain. User reads omit password hashes and omit `api_key` unless the caller has the `api_key` permission.

## Devices

A device is a desk phone. The MAC address is `device_address`. You can also send `device_mac_address`.

```text
GET /app/api/7/devices?key=YOUR_API_KEY
GET /app/api/7/device_lines?key=YOUR_API_KEY&device_uuid=DEVICE_UUID
```

Create or update the device and its lines in one `POST` to `/app/api/7/devices`. [Devices](../resources/devices.md) shows the body.

After the device row is saved, ask the phone to fetch its config:

```text
GET /app/api/7/device_provision?key=YOUR_API_KEY&device_uuid=DEVICE_UUID
```

Reboot a registered phone:

```text
GET /app/api/7/device_reboot?key=YOUR_API_KEY&device_uuid=DEVICE_UUID
```

These calls need `device_provision` and `device_reboot`. The phone still downloads its config from FusionPBX provisioning.

## Voicemail

List mailboxes:

```text
GET /app/api/7/voicemails?key=YOUR_API_KEY
```

Create or update a mailbox with `POST /app/api/7/voicemails`. `voicemail_id` is usually the extension number. `voicemail_mail_to` is the address that receives the message.

List messages for one mailbox:

```text
GET /app/api/7/voicemail_messages?key=YOUR_API_KEY&voicemail_uuid=VOICEMAIL_UUID
```

Download a message or greeting from [Call history and files](history-and-files.md).
