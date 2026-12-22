# Call recordings

Set `user_record` on an extension to `all`, `inbound`, `outbound`, or `local`. An empty value turns recording off.

Set `destination_record` on a destination to record inbound calls.

List recordings with `GET /app/api/7/view_call_recordings?limit=30&offset=0`.

Download one recording with `GET /app/api/7/call_recording?uuid={xml_cdr_uuid}`. Add `type=base64` for a base64 body. The default response is the binary file.
