# Finding and filtering rows

List calls accept query parameters. You can combine them.

## Choose a domain

```text
GET /app/api/7/extensions?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

Leave `domain_uuid` off to use the API user's domain.

To read every domain, pass `domain_uuid=all`. That call needs the table permission that ends in `_all`, such as `extension_all`.

A key with `domain_view` can pass one other domain's UUID. Omit `domain_uuid` to stay in the key user's domain.

## Return only some columns

```text
GET /app/api/7/dialplans?key=YOUR_API_KEY&fields=dialplan_name,dialplan_number,dialplan_enabled
```

You can also repeat `fields[]`:

```text
GET /app/api/7/dialplans?key=YOUR_API_KEY&fields[]=dialplan_name&fields[]=dialplan_number
```

## Page through rows

```text
GET /app/api/7/xml_cdr?key=YOUR_API_KEY&limit=100&offset=0&order_by=start_epoch desc
```

`limit` is the page size. `offset` is how many rows to skip. `order_by` is a column name, and you can add `asc` or `desc`.

## Filter by a column

Any column name can be a filter:

```text
GET /app/api/7/dialplans?key=YOUR_API_KEY&dialplan_context=public
```

That call returns dialplans whose context is `public`.

## Filter by a range

Send the column name twice, with `[]` after the name. The first value is the start. The second value is the end. Both ends are included.

```text
GET /app/api/7/xml_cdr?key=YOUR_API_KEY&start_stamp[]=2021-02-01 00:00:00&start_stamp[]=2021-02-25 00:00:00
```

Encode spaces in the URL when your HTTP client does not do that for you.

## Read one row

```text
GET /app/api/7/extensions/EXTENSION_UUID?key=YOUR_API_KEY
```

The response is an array with one object. Child rows are nested. An extension includes `extension_users`. A device includes `device_lines`.

## Write several tables at once

One `POST` body can contain more than one table. The API writes each array in the same request.

```json
{
  "domains": [{ "domain_uuid": "DOMAIN_UUID", "domain_name": "pbx.example.com", "domain_enabled": "true" }],
  "users": [{ "user_uuid": "USER_UUID", "domain_uuid": "DOMAIN_UUID", "username": "admin", "user_enabled": "true" }]
}
```

A UUID that is already stored updates that row. A new UUID inserts a row.
