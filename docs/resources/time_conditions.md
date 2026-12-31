# Time conditions

A time condition sends a call to one place during the hours you set and to another place otherwise. FusionPBX stores the condition as a dialplan. Permissions are `time_condition_view`, `time_condition_add`, `time_condition_edit`, and `time_condition_delete`.

## write_dialplan

Set `write_dialplan` to a truthy value (`true`, `"true"`, `1`, or `"yes"`) when the API should write the dialplan, the dialplan details, and `dialplan_xml`. If `write_dialplan` is missing or falsy, the API stores the time condition fields you send and leaves the dialplan details and XML to the caller. That keeps older clients that still write `/dialplans` working.

When `write_dialplan` is truthy, do not send `dialplan_details` or `dialplan_xml`. The API rebuilds both from the hours and destinations.

## List time conditions

```text
GET /app/api/7/time_conditions?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

Each row includes the dialplan fields, `hours`, `time_condition_action`, `time_condition_anti_action`, and `dialplan_details`.

## Read one time condition

```text
GET /app/api/7/time_conditions/DIALPLAN_UUID?key=YOUR_API_KEY
```

## Create or update a time condition

```json
{
  "time_conditions": [
    {
      "write_dialplan": true,
      "domain_uuid": "DOMAIN_UUID",
      "time_condition_name": "Office hours",
      "time_condition_extension": "6123",
      "time_condition_enabled": "true",
      "hours": [
        {
          "wday": "2-6",
          "time_of_day": "08:00-17:00"
        }
      ],
      "time_condition_action": "transfer:2000 XML pbx.example.com",
      "time_condition_anti_action": "transfer:2001 XML pbx.example.com"
    }
  ]
}
```

| Field | Meaning |
| --- | --- |
| `domain_uuid` | Customer domain. Omit it to use the key user's domain. |
| `time_condition_uuid` | Dialplan UUID. Omit it to create a new row. `dialplan_uuid` is accepted as well. |
| `time_condition_name` | Name. `dialplan_name` is accepted as well. |
| `time_condition_extension` | Number callers dial. `dialplan_number` is accepted as well. |
| `time_condition_enabled` | `true` or `false`. `dialplan_enabled` is accepted as well. |
| `hours` | One group, or a list of groups. Each group can set `wday`, `time_of_day`, `hour`, `mon`, `mday`, `year`, `week`, `mweek`, `date_time`, or a `conditions` list. A group may also set its own `destination`. |
| `time_condition_action` | Destination used when the hours match. Use the same `app:data` value as the destination catalog. |
| `time_condition_anti_action` | Destination used otherwise. |
| `dialplan_order` | Dialplan order. Defaults to `333`. |
| `dialplan_context` | Dialplan context. Defaults to the domain name. |
| `dialplan_description` | Optional description. |
| `write_dialplan` | When truthy, the API writes details and regenerates `dialplan_xml`. |

A `time-of-day` start is stored one minute later as `minute-of-day`, matching FusionPBX.

The response includes `dialplan_uuid`, `dialplan_xml`, `hours`, and both destinations.

The API clears the dialplan cache for that context after the write.

## Delete a time condition

```text
DELETE /app/api/7/time_conditions/DIALPLAN_UUID?key=YOUR_API_KEY
```

The delete removes the dialplan and its details.
