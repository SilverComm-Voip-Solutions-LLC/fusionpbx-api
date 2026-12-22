# Call history and files

A domain key can read call history for its own domain and download the audio that belongs to that domain. Omit `domain_uuid`.

## Call history

```text
GET /app/api/7/xml_cdr?key=YOUR_API_KEY&limit=100&offset=0&order_by=start_epoch desc
```

The permission is `xml_cdr_view`. The list contains every call leg in the key user's domain.

The FusionPBX web interface treats `xml_cdr_view` differently for the `user` group. There, a regular user sees calls tied to their own account. This API does not apply that filter. A key with `xml_cdr_view` sees the domain. Give that permission to a domain administrator key. Do not give it to a key that should see one person's calls.

Search a date range by sending `start_stamp` twice:

```text
GET /app/api/7/xml_cdr?key=YOUR_API_KEY&start_stamp[]=2021-02-01 00:00:00&start_stamp[]=2021-02-25 00:00:00
```

[Call history](../resources/xml_cdr.md) shows column filters and paging.

## Call recordings

Turn recording on by setting `user_record` on the extension, or `destination_record` on the inbound number.

List recorded calls:

```text
GET /app/api/7/view_call_recordings?key=YOUR_API_KEY&limit=30&offset=0
```

That list needs `call_recording_view`. The rows stay in the key user's domain.

Download one recording:

```text
GET /app/api/7/call_recording?key=YOUR_API_KEY&uuid=XML_CDR_UUID
```

The default response is the audio file. Add `type=base64` when you want the file inside JSON. This call needs `call_recording`.

## Voicemail audio

```text
GET /app/api/7/voicemail_messages/MESSAGE_UUID?key=YOUR_API_KEY
GET /app/api/7/voicemail_greetings/GREETING_UUID?key=YOUR_API_KEY
```

The row includes the audio as base64. A delete removes the row and the file.

## IVR sound files

```text
GET /app/api/7/recordings?key=YOUR_API_KEY
GET /app/api/7/recordings/RECORDING_UUID?key=YOUR_API_KEY
```

These recordings are the sound files used by IVR menus. They are not the call recordings above.

## Fax

List stored fax files:

```text
GET /app/api/7/fax_files?key=YOUR_API_KEY
```

Download one file:

```text
GET /app/api/7/get_fax?key=YOUR_API_KEY&uuid=FAX_FILE_UUID
```

Send a fax by writing a `fax_queue` row with `fax_status` set to `waiting` and the file in `fax_base64`. [Fax](../resources/fax.md) shows the body.

## What this API does not return yet

These official actions are not implemented:

- `recent_calls`
- `missed_calls`
- `new_messages`
- `extension_summary`

Until those exist, use `xml_cdr` for call history and `voicemail_messages` for mailbox messages. Filter the rows in your own program if you need only missed calls or only new messages.
