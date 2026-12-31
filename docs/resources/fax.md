# Fax

Use the fax queue to send a fax. Use `get_fax` to download a fax that the PBX already stored.

A fax server row is `POST /app/api/7/fax`. Set `write_dialplan` to a truthy value when the API should write the fax dialplan and `dialplan_xml`. If `write_dialplan` is missing or falsy, write the dialplan yourself.

## Send a fax

```json
{
  "fax_queue": [
    {
      "fax_queue_uuid": "QUEUE_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "fax_uuid": "FAX_SERVER_UUID",
      "hostname": "pbx-host",
      "fax_caller_id_name": "Front desk",
      "fax_caller_id_number": "12025550100",
      "fax_number": "12025550199",
      "fax_filename": "document.tif",
      "fax_base64": "BASE64_FILE",
      "fax_status": "waiting"
    }
  ]
}
```

`fax_uuid` is the fax server. `hostname` must match the PBX host name. `fax_status` must be `waiting` so the fax service picks the row up.

`fax_base64` is the file contents. Use a `.tif` or `.pdf` name in `fax_filename`. The API writes that file and stores the queue row.

## Download a stored fax

```text
GET /app/api/7/get_fax?key=YOUR_API_KEY&uuid=FAX_FILE_UUID
```

`uuid` is the `fax_file_uuid` from the fax files table. The response includes the file as base64 in `result`. This call needs the `get_fax` permission.
