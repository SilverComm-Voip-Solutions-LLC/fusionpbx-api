# Live phones and calls

A domain key can ask which phones in its domain are registered. Other live-call commands talk to the whole switch.

## Registered phones

```text
GET /app/api/7/show_registrations?key=YOUR_API_KEY
```

Leave `domain_uuid` off. The API keeps registrations whose realm matches the key user's domain. Each row includes the extension, the phone's address, and the registration status.

This call needs `show_registrations`.

## Place a call

```text
GET /app/api/7/originate?key=YOUR_API_KEY&extension=1007&destination=1004&auto_answer=true
```

`originate` rings `extension`, then connects that call to `destination`. This places a real call. Grant `originate` only when the customer asked for click to call.

The command does not check that the extension belongs to the key user's domain. Give this permission only to a key you trust with the extensions it will name.

## Conferences

Saved conference rooms are table rows:

```text
GET /app/api/7/conferences?key=YOUR_API_KEY
```

Live conference control is `GET /app/api/7/conference`. That command lists and controls conferences on the switch. It does not filter the list to the key user's domain. Do not grant `conference_view` to a customer key if that key must not see or control another tenant's live conference.

[Conferences](../resources/conferences.md) lists the saved-room URLs and the live actions.

## Call centers

Queue, agent, and tier setup are table rows in the domain:

```text
GET /app/api/7/call_center_queues?key=YOUR_API_KEY
GET /app/api/7/call_center_agents?key=YOUR_API_KEY
GET /app/api/7/call_center_tiers?key=YOUR_API_KEY
```

Live agent and queue state uses `callcenter_config`. That command talks to FreeSWITCH and does not filter by domain. Keep `callcenter_config` off a customer key.

## Calls a customer key should not make

These commands return or change live calls for the PBX. They do not limit the result to one domain:

- `show_calls`
- `show_channels`
- `uuid_transfer`
- `uuid_kill`

[What a domain key cannot do](limits.md) lists the rest of the PBX-wide calls.

## Webhooks

A customer often wants their own URL to hear about a registration or an answered call. The webhook worker can filter by domain name. The subscription lives in `/etc/fusionpbx/api.conf` on the PBX. A domain key cannot add that subscription through the API.

Ask the PBX operator to add a block with the customer's `domain_name` and URL. [Webhooks](../webhooks.md) shows the file format.
