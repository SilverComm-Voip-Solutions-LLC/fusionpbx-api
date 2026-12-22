# Campaigns

Campaign dialer tables are available after that application is installed.

`GET /app/api/7/campaigns` lists campaigns. Permission: `campaign_view`.

The same table access works for `campaign_queues`, `campaign_logs`, `campaign_lists`, `campaign_list_destinations`, `campaign_do_not_contact`, and `campaign_caller_id`.

`POST` inserts or updates a row. `DELETE` removes the row named by its UUID.
