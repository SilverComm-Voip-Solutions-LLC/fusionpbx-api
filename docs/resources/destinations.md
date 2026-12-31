# Destinations

A destination is an inbound phone number. It tells the PBX where to send a call that arrives on that number. To fill an action dropdown, read [Destination catalog](destination_catalog.md) and save the selected `action`.

Permissions are `destination_view`, `destination_add`, `destination_edit`, and `destination_delete`.

## List destinations

```text
GET /app/api/7/destinations?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

To list inbound numbers for every domain:

```text
GET /app/api/7/destinations?key=YOUR_API_KEY&domain_uuid=all
```

`domain_uuid=all` needs `destination_all`.

## write_dialplan

Set `write_dialplan` to a truthy value when the API should write the linked dialplan and `dialplan_xml` from the destination row. If `write_dialplan` is missing or falsy, send the destination and the matching dialplan together, as shown below.

## Create a destination and its dialplan

Send the destination and the matching dialplan in one request. The dialplan is what FreeSWITCH uses to route the call.

```json
{
  "destinations": [
    {
      "domain_uuid": "DOMAIN_UUID",
      "destination_uuid": "DESTINATION_UUID",
      "dialplan_uuid": "DIALPLAN_UUID",
      "destination_type": "inbound",
      "destination_number": "12025550100",
      "destination_context": "public",
      "destination_enabled": "true",
      "destination_type_voice": "1"
    }
  ],
  "dialplans": [
    {
      "domain_uuid": "DOMAIN_UUID",
      "dialplan_uuid": "DIALPLAN_UUID",
      "dialplan_context": "public",
      "dialplan_name": "12025550100",
      "dialplan_number": "12025550100",
      "dialplan_xml": "<extension name=\"12025550100\"></extension>",
      "dialplan_enabled": "true"
    }
  ]
}
```

Use the same `dialplan_uuid` on both rows. Put the real dialplan XML in `dialplan_xml`.

Set `destination_type_voice`, `destination_type_fax`, `destination_type_text`, or `destination_type_emergency` to the string `1` when that type applies.

To record calls for the number, set `destination_record` to `"true"`.

The API clears the public dialplan cache after the write.

## Delete a destination

```text
DELETE /app/api/7/destinations/DESTINATION_UUID?key=YOUR_API_KEY
```

The delete also removes the dialplan named by `dialplan_uuid`, and that dialplan's details.
