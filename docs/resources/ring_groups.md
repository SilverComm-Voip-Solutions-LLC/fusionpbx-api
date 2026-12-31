# Ring groups

A ring group rings several extensions when someone calls its number. Read [Destination catalog](destination_catalog.md) to fill the timeout action dropdown.

Permissions are `ring_group_view`, `ring_group_add`, `ring_group_edit`, and `ring_group_delete`.

## List ring groups

```text
GET /app/api/7/ring_groups?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

Each ring group includes `ring_group_destinations`.

## write_dialplan

Set `write_dialplan` to a truthy value when the API should write the linked dialplan and `dialplan_xml`. If `write_dialplan` is missing or falsy, the API writes the ring group row and expects the caller to write the dialplan.

## Create or update a ring group

```json
{
  "ring_groups": [
    {
      "write_dialplan": true,
      "ring_group_uuid": "RING_GROUP_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "ring_group_name": "Sales",
      "ring_group_extension": "3000",
      "ring_group_context": "pbx.example.com",
      "ring_group_enabled": "true",
      "ring_group_destinations": [
        {
          "ring_group_destination_uuid": "DESTINATION_UUID",
          "domain_uuid": "DOMAIN_UUID",
          "ring_group_uuid": "RING_GROUP_UUID",
          "destination_number": "1001",
          "destination_enabled": "true"
        }
      ]
    }
  ]
}
```

## Delete a ring group

```text
DELETE /app/api/7/ring_groups/RING_GROUP_UUID?key=YOUR_API_KEY
```

The delete also removes the ring group destinations, users, and, when the row names a `dialplan_uuid`, that dialplan.
