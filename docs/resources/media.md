# Audio files

Recordings, voicemail messages, and voicemail greetings are table rows plus an audio file. A read returns the row and the file as base64.

## Download a recording

```text
GET /app/api/7/recordings/RECORDING_UUID?key=YOUR_API_KEY
```

The row includes `recording_base64`. These recordings are the sound files used by IVR menus and similar features.

## Download a voicemail message

```text
GET /app/api/7/voicemail_messages/MESSAGE_UUID?key=YOUR_API_KEY
```

The row includes `message_base64`.

## Download a voicemail greeting

```text
GET /app/api/7/voicemail_greetings/GREETING_UUID?key=YOUR_API_KEY
```

The row includes `greeting_base64`.

## Delete a file

```text
DELETE /app/api/7/recordings/RECORDING_UUID?key=YOUR_API_KEY
DELETE /app/api/7/voicemail_messages/MESSAGE_UUID?key=YOUR_API_KEY
DELETE /app/api/7/voicemail_greetings/GREETING_UUID?key=YOUR_API_KEY
```

The delete removes the database row and the audio file.

## Older download URLs

These calls still return the file as base64:

```text
GET /app/api/7/get_recording?key=YOUR_API_KEY&uuid=RECORDING_UUID
GET /app/api/7/get_voicemail?key=YOUR_API_KEY&uuid=MESSAGE_UUID
```

Prefer the table URLs above. They return the row and the audio together.
