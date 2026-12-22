# Call history

Call history is stored in `xml_cdr`. Each row is one call leg.

Permission is `xml_cdr_view`. Without `xml_cdr_domain`, the list contains calls for the extensions assigned to the API user. `xml_cdr_domain` returns the whole domain.

## List recent calls

```text
GET /app/api/7/xml_cdr?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID&limit=100&offset=0&order_by=start_epoch desc
```

`limit` is the page size. `offset` skips rows. The example returns the newest calls first.

## Choose columns

```text
GET /app/api/7/xml_cdr?key=YOUR_API_KEY&fields=xml_cdr_uuid,domain_name,caller_id_number,destination_number,start_stamp
```

## Search a date range

Send `start_stamp` twice. The first value is the start of the range. The second value is the end.

```text
GET /app/api/7/xml_cdr?key=YOUR_API_KEY&fields=xml_cdr_uuid,start_stamp&start_stamp[]=2021-02-01 00:00:00&start_stamp[]=2021-02-25 00:00:00
```

`end_stamp[]` works the same way for the end time of the call.

## Download the recording for a call

If the row has a recording, use the call UUID with [call recordings](call_recordings.md).
