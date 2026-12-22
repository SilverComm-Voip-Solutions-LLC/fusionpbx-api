# Voicemails

A voicemail box belongs to a mailbox number, usually the same number as the extension.

Permissions are `voicemail_view`, `voicemail_add`, `voicemail_edit`, and `voicemail_delete`.

## List voicemail boxes

```text
GET /app/api/7/voicemails?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

## Create or update a mailbox

```json
{
  "voicemails": [
    {
      "voicemail_uuid": "VOICEMAIL_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "voicemail_id": "1001",
      "voicemail_password": "1234",
      "voicemail_mail_to": "alex@example.com",
      "voicemail_enabled": "true",
      "voicemail_description": "Alex"
    }
  ]
}
```

To rename the mailbox, send the same `voicemail_uuid` with a new `voicemail_id`.

Send boolean fields as `"true"` or `"false"`.

## Delete a mailbox

```text
DELETE /app/api/7/voicemails/VOICEMAIL_UUID?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

Messages and greetings are separate tables. [Audio files](media.md) shows how to download them.
