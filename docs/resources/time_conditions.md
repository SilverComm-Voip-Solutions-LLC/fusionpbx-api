# Time conditions

A time condition sends a call to one place during business hours and to another place after hours. FusionPBX stores the condition as a dialplan.

## Find time conditions

List the domain dialplans and look for the time condition rows:

```text
GET /app/api/7/dialplans?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

Read one row, including its details:

```text
GET /app/api/7/dialplans/DIALPLAN_UUID?key=YOUR_API_KEY
```

## Create or change a time condition

Write the dialplan and its `dialplan_details` in one request. [Dialplans](dialplans.md) shows the body shape.

The API clears the cache for `dialplan_context` after the write. The new hours take effect on the next call that loads that dialplan.
