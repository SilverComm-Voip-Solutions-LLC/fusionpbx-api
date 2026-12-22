# Recordings, messages, and greetings

`GET /app/api/7/recordings/{recording_uuid}` returns the row and `recording_base64`.

`GET /app/api/7/voicemail_messages/{voicemail_message_uuid}` returns the row and `message_base64`.

`GET /app/api/7/voicemail_greetings/{voicemail_greeting_uuid}` returns the row and `greeting_base64`.

`DELETE` on those paths removes the database row and the audio file.

The older paths `get_recording` and `get_voicemail` still return the file as base64.
