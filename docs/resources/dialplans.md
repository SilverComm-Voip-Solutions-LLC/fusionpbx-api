# Dialplans

`GET /app/api/7/dialplans` lists dialplans for a domain. Callers with `dialplan_global` also receive rows whose `domain_uuid` is null.

Filter outbound routes with `app_uuid=8c914ec3-9fc0-8ab5-4cda-6c9288bdc9a3`. Filter public routes with `dialplan_context=public`.

`POST /app/api/7/dialplans` inserts or updates a dialplan. Include `dialplan_details` to write the conditions and actions.

`DELETE /app/api/7/dialplans/{dialplan_uuid}` removes the dialplan and its details.
