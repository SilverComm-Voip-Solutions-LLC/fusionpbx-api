# FusionPBX API

This API reads and writes FusionPBX data over HTTPS.

## Start here

- [Authentication](auth.md)
- [Query parameters](query.md)
- [Install](install.md)
- [Plugins](plugins.md)
- [Webhooks](webhooks.md)

## Tables

Every FusionPBX table is available as `/app/api/7/{table}` where `{table}` is the table name without the `v_` prefix. Documented examples:

- [Extensions](resources/extensions.md)
- [Domains](resources/domains.md)
- [Users](resources/users.md)
- [Voicemails](resources/voicemails.md)
- [Destinations](resources/destinations.md)
- [Devices](resources/devices.md)
- [Gateways](resources/gateways.md)
- [Dialplans](resources/dialplans.md)
- [IVR menus](resources/ivr_menus.md)
- [Ring groups](resources/ring_groups.md)
- [Time conditions](resources/time_conditions.md)
- [Call centers](resources/call_centers.md)
- [Campaigns](resources/campaigns.md)
- [Fax](resources/fax.md)
- [XML CDR](resources/xml_cdr.md)
- [Call recordings](resources/call_recordings.md)
- [Conferences](resources/conferences.md)
- [Recordings, voicemail messages, and greetings](resources/media.md)

Base path: `/app/api/7`.

API versions 5, 6, and 7 use the same request shape. This service serves version 7.
