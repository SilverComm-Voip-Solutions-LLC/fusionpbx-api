# Webhooks

A webhook sends FreeSWITCH events to a URL you choose. Use it when another system should hear about a registration, an answered call, or a finished fax.

## Write a subscription

Create `/etc/fusionpbx/api.conf` if it does not exist. Each subscription is a numbered block.

```ini
event.0.event_name = 'CHANNEL_ANSWER'
event.0.event_subclass = ''
event.0.url = 'https://hooks.example.com/calls'
event.0.domain_name = 'pbx.example.com'

event.1.event_name = 'CUSTOM'
event.1.event_subclass = 'sofia::register'
event.1.url = 'https://hooks.example.com/register'
event.1.domain_name = 'pbx.example.com'
```

| Field | Meaning |
| --- | --- |
| `event_name` | The FreeSWITCH event name, such as `CHANNEL_ANSWER` or `CUSTOM`. |
| `event_subclass` | The subclass for a `CUSTOM` event. Leave it empty for other events. |
| `url` | The address that receives the event. |
| `domain_name` | Send the event when it belongs to this domain. Leave it empty to send every match. |

A finished incoming fax uses `event_name` `CUSTOM` and `event_subclass` `spandsp::rxfaxresult`.

## Start the worker

```bash
fusionpbx-api-webhooks
```

The worker reads `/etc/fusionpbx/api.conf`, connects to the FreeSWITCH event socket, and watches every event. When an event matches a subscription, the worker sends the event fields as JSON with `POST`.

Restart the worker after you edit the config file. The worker reads the file when it starts.

## What your URL receives

The body is a JSON object of event fields. Field names are the FreeSWITCH names, such as `Event-Name` and `Caller-Caller-ID-Number`.

Your URL should return a success status. The worker does not retry a failed delivery.
