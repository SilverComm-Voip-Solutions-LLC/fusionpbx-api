# XML CDR

`GET /app/api/7/xml_cdr` lists call detail records.

```
/app/api/7/xml_cdr?limit=100&offset=2&order_by=start_epoch desc
```

Select columns with `fields`. Limit a date range with two values:

```
/app/api/7/xml_cdr?fields=xml_cdr_uuid,domain_uuid,domain_name,context,start_stamp&start_stamp[]=2021-02-01 00:00:00&start_stamp[]=2021-02-25 00:00:00
```

`end_stamp[]` works the same way.
