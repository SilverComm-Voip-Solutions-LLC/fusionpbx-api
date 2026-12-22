# Live phones and calls

A domain key can see registered phones and active calls in its domain. It can also provision a phone, place a call, and hang up a call in that domain.

Leave `domain_uuid` off these calls.

## Registered phones

```text
GET /app/api/7/show_registrations?key=YOUR_API_KEY
```

The API keeps registrations whose realm matches the key user's domain. Each row includes the extension, the phone's address, and the registration status.

This call needs `registration_domain`. The older name `show_registrations` still works.

## Provision or reboot a phone

```text
GET /app/api/7/device_provision?key=YOUR_API_KEY&extension=1001
GET /app/api/7/device_reboot?key=YOUR_API_KEY&mac=001122334455
```

`device_provision` asks the phone to fetch its config. `device_reboot` reboots a phone that is registered. You can also pass `device_uuid`.

These calls need `device_provision` and `device_reboot`. The phone must belong to the key user's domain.

## Active calls

```text
GET /app/api/7/show_calls?key=YOUR_API_KEY
GET /app/api/7/show_channels?key=YOUR_API_KEY
```

The result contains calls whose context is the key user's domain. Copy the call `uuid` when you need to hang the call up.

These calls need `call_active_view`. Do not grant `call_active_all` to a customer key.

## Place a call

```text
GET /app/api/7/originate?key=YOUR_API_KEY&extension=1007&destination=1004&auto_answer=true
```

`originate` rings `extension`, then connects that call to `destination`. The extension must belong to the key user's domain. This places a real call. Grant `originate` only when the customer asked for click to call.

## End a call

```text
GET /app/api/7/hangup?key=YOUR_API_KEY&uuid=CALL_UUID
```

`hangup` ends the call named by `uuid`. `uuid_kill` does the same thing. The call must belong to the key user's domain. The permission is `call_active_hangup`.

## Conferences

Saved conference rooms are table rows:

```text
GET /app/api/7/conferences?key=YOUR_API_KEY
```

Live conference control is `GET /app/api/7/conference`. A domain key can list and control a conference in its own domain. Kick needs `conference_interactive_kick`. [Conferences](../resources/conferences.md) lists the saved-room URLs and the live actions.

## Call centers

Queue, agent, and tier setup are table rows in the domain:

```text
GET /app/api/7/call_center_queues?key=YOUR_API_KEY
GET /app/api/7/call_center_agents?key=YOUR_API_KEY
GET /app/api/7/call_center_tiers?key=YOUR_API_KEY
```

Live `callcenter_config` can change an agent or queue whose name ends with `@` and the domain name. A list of every agent on the switch is refused for a domain key. Keep broad `callcenter_config` use on an operator key.

## SMS

List texts stored by the Messages app:

```text
GET /app/api/7/messages?key=YOUR_API_KEY&message_direction=inbound
```

That list needs `message_view`.

Send a text through the Messages provider:

```text
GET /app/api/7/message_send?key=YOUR_API_KEY&message_from=15551212&message_to=15559876&message_text=Hello
```

`message_from` is the SMS destination number in the domain. The call needs `message_add`. Leave `domain_uuid` off the URL. The Messages `message_queue` service must be running, or the row stays `waiting`.

## Webhooks

A customer can save a URL that receives events for the domain:

```text
POST /app/api/7/api_events?key=YOUR_API_KEY
```

Send `api_event_name`, `api_event_url`, and `api_event_enabled`. The API stores the row in the key user's domain. For an inbound text, set `api_event_name` to `CUSTOM` and `api_event_subclass` to `messages::inbound`. [Webhooks](../webhooks.md) shows the body, headers, and the older `api.conf` file.
