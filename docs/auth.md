# Authentication

Send the user API key as `key` in the query string, or as `Authorization: Basic <api_key>`.

The key belongs to a row in `v_users`. The API loads that user's groups and permissions.

A request with no key, or with an unknown key, returns HTTP 401 and `{"code":"401","message":"Unauthorized"}`.

A request that lacks a required permission returns HTTP 403. The message names the missing permission.

`GET /app/api/7/api_key?username=&password=` returns the API key for that user. This call does not need an existing key.
