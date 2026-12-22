# Users

`GET /app/api/7/users` lists users for the API user's domain. `domain_uuid` selects another domain when the caller has `domain_view`.

`POST /app/api/7/users` inserts or updates a user. A `user_settings` array inside the user row writes settings.

`DELETE /app/api/7/users/{user_uuid}` removes the user.
