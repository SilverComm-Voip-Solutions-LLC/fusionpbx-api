# Dialplans

A dialplan is a routing rule. Inbound numbers, outbound routes, and time conditions are stored as dialplans.

Apps that need a dialplan also accept `write_dialplan`. When that flag is truthy, save the app row and let the API write the dialplan. When it is missing or falsy, write the dialplan yourself. [Time conditions](time_conditions.md) and [Call flows](call_flows.md) show the flag.

Permissions are `dialplan_view`, `dialplan_add`, `dialplan_edit`, and `dialplan_delete`. Reading shared dialplans also needs `dialplan_global`.

## List dialplans

```text
GET /app/api/7/dialplans?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

A user with `dialplan_global` also receives rows that have no domain. Those rows are shared templates.

Useful filters:

```text
GET /app/api/7/dialplans?key=YOUR_API_KEY&dialplan_context=public
GET /app/api/7/dialplans?key=YOUR_API_KEY&app_uuid=8c914ec3-9fc0-8ab5-4cda-6c9288bdc9a3
```

The first call lists public routes. The second call lists outbound routes.

## Read one dialplan

```text
GET /app/api/7/dialplans/DIALPLAN_UUID?key=YOUR_API_KEY
```

The response includes `dialplan_details`.

## Create or update a dialplan

```json
{
  "dialplans": [
    {
      "dialplan_uuid": "DIALPLAN_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "dialplan_context": "pbx.example.com",
      "dialplan_name": "local_extension",
      "dialplan_order": "100",
      "dialplan_enabled": "true",
      "dialplan_xml": "<extension name=\"local_extension\"></extension>",
      "dialplan_details": []
    }
  ]
}
```

Put the conditions and actions in `dialplan_details` when you want to write them with the dialplan.

## Delete a dialplan

```text
DELETE /app/api/7/dialplans/DIALPLAN_UUID?key=YOUR_API_KEY
```

The delete also removes the dialplan details.
