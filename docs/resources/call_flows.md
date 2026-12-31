# Call flows

A call flow is a day and night switch with its own extension. FusionPBX also stores a linked dialplan that matches the extension and feature code, sets `call_flow_uuid`, and runs `call_flow.lua`.

Permissions are `call_flow_view`, `call_flow_add`, `call_flow_edit`, and `call_flow_delete`.

## write_dialplan

Set `write_dialplan` to a truthy value (`true`, `"true"`, `1`, or `"yes"`) when the API should write the linked dialplan and `dialplan_xml`. If `write_dialplan` is missing or falsy, the API writes only the `v_call_flows` row and expects the caller to write the dialplan. Do not send `dialplan_xml` when `write_dialplan` is truthy.

## List call flows

```text
GET /app/api/7/call_flows?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

## Create or update a call flow

```json
{
  "call_flows": [
    {
      "write_dialplan": true,
      "domain_uuid": "DOMAIN_UUID",
      "call_flow_name": "Night switch",
      "call_flow_extension": "7000",
      "call_flow_feature_code": "*30",
      "call_flow_status": "true",
      "call_flow_context": "pbx.example.com",
      "call_flow_enabled": "true",
      "call_flow_app": "transfer",
      "call_flow_data": "2000 XML pbx.example.com",
      "call_flow_alternate_app": "transfer",
      "call_flow_alternate_data": "2001 XML pbx.example.com"
    }
  ]
}
```

| Field | Meaning |
| --- | --- |
| `domain_uuid` | Customer domain. Omit it to use the key user's domain. |
| `call_flow_uuid` | Row UUID. Omit it to create a new row. |
| `call_flow_name` | Name stored on the row and the dialplan. |
| `call_flow_extension` | Extension that runs the call flow. |
| `call_flow_feature_code` | Feature code that toggles the flow. |
| `call_flow_status` | `true` when the flow is on. `call_flow.lua` reads this column. |
| `call_flow_app` / `call_flow_data` | Destination used when the flow is on. |
| `call_flow_alternate_app` / `call_flow_alternate_data` | Destination used when the flow is off. |
| `call_flow_label` / `call_flow_alternate_label` | Optional labels. |
| `call_flow_sound` / `call_flow_alternate_sound` | Optional sounds. |
| `call_flow_pin_number` | Optional PIN. |
| `call_flow_context` | Context. Defaults to the domain name when the API writes the dialplan. |
| `call_flow_enabled` | Enables the flow and, when the API writes the dialplan, `dialplan_enabled`. |
| `call_flow_description` | Optional description. |
| `write_dialplan` | When truthy, the API writes or updates the linked dialplan. |

Changing the extension, feature code, name, or enabled flag updates that dialplan. Changing only the on or off destinations can be done on the row, because `call_flow.lua` reads those columns.

The API clears the call-flow dialplan cache after the write.

## Delete a call flow

```text
DELETE /app/api/7/call_flows/CALL_FLOW_UUID?key=YOUR_API_KEY
```

The delete removes the call flow row and, when the row names a `dialplan_uuid`, that dialplan and its details.
