# Authenticate

Authenticate lets a client call the API with a user API key and rejects a call with no key.

## Sub-features

- `auth-missing` rejects a request with no key.
- `auth-query` accepts `?key=`.
- `auth-header` accepts `Authorization: Basic`.

## How to get to it (user POV)

- Call any `/app/api/7/{resource}` URL.
- Put the key in the query string or the Authorization header.

## Driving it with control-fusionpbx-api

Preconditions:

- Doctor reports healthy.

- **Missing key.** Run `curl -sS -o /tmp/auth-missing.json -w '%{http_code}' http://127.0.0.1:18089/app/api/7/extensions`. The status is `401`.
- **Query key.** Run `curl -fsS 'http://127.0.0.1:18089/app/api/7/extensions?key=verify-api-key-32-characters-ok&domain_uuid=11111111-1111-1111-1111-111111111111'`. The body is a JSON array.
- **Header key.** Run the same list with `-H 'Authorization: Basic verify-api-key-32-characters-ok'` and no query key. The body is a JSON array.

## Gotchas

- A 200 from `/health` does not prove API key auth.
- The seed key is only for the Docker stand-in.
