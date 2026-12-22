# Campaigns

Campaign tables exist after the campaign dialer is installed. If the table is missing, the API returns HTTP 404 for that name.

## List campaigns

```text
GET /app/api/7/campaigns?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

This call needs `campaign_view`.

## Other campaign tables

Use the same URL pattern for these tables:

- `campaign_queues`
- `campaign_logs`
- `campaign_lists`
- `campaign_list_destinations`
- `campaign_do_not_contact`
- `campaign_caller_id`

Read one row first if you need to see the column names. Then send those columns in a `POST` to create or update a row.

## Delete a campaign

```text
DELETE /app/api/7/campaigns/CAMPAIGN_UUID?key=YOUR_API_KEY
```
