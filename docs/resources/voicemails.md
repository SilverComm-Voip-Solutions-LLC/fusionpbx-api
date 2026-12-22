# Voicemails

`GET /app/api/7/voicemails` lists voicemail rows for a domain.

`POST /app/api/7/voicemails` inserts or updates a row keyed by `voicemail_uuid`.

`DELETE /app/api/7/voicemails/{voicemail_uuid}` removes the row.

Send boolean fields as the strings `true` and `false`.
