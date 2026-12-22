# Webhooks

The webhook worker reads subscriptions from `/etc/fusionpbx/api.conf`.

Each subscription names an event, an optional subclass, a destination URL, and an optional domain name.

The worker connects to FreeSWITCH event socket, matches incoming events, and POSTs the event fields to the URL.

Start it with `fusionpbx-api-webhooks`.
