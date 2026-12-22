# Destinations

`GET /app/api/7/destinations` lists destinations for one domain. `domain_uuid=all` lists every domain and requires `domain_view`.

`POST /app/api/7/destinations` accepts a `destinations` array and a `dialplans` array in the same body. Both rows are stored.

`DELETE /app/api/7/destinations/{destination_uuid}` removes the destination and the dialplan named by `dialplan_uuid`.

`destination_type_voice`, `destination_type_fax`, `destination_type_text`, and `destination_type_emergency` use the string `1` when set.
