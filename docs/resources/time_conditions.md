# Time conditions

Time conditions are dialplan rows. List them with `GET /app/api/7/dialplans?domain_uuid=`.

Create or update the dialplan and its `dialplan_details` in one POST to `/app/api/7/dialplans`.

A write clears the dialplan cache for `dialplan_context`.
