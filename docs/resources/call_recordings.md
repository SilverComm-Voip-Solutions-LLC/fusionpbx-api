# Call recordings

You can turn recording on for an extension or for an inbound number. Recorded calls appear in the call recording list.

## Record an extension

Update the extension and set `user_record`:

```json
{
  "extensions": [
    {
      "extension_uuid": "EXTENSION_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "extension": "1001",
      "user_record": "all"
    }
  ]
}
```

`user_record` can be `all`, `inbound`, `outbound`, or `local`. An empty value turns recording off.

## Record an inbound number

Update the destination and set `destination_record` to `"true"`.

## List recordings

```text
GET /app/api/7/view_call_recordings?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID&limit=30&offset=0
```

Each row is a call that has a recording file. The row UUID is `xml_cdr_uuid`.

## Download one recording

```text
GET /app/api/7/call_recording?key=YOUR_API_KEY&uuid=XML_CDR_UUID
```

The default response is the audio file. Add `type=base64` when you want the file inside JSON.

This call needs the `call_recording` permission.
