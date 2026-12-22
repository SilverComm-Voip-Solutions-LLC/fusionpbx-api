# Webhooks

A webhook sends FreeSWITCH events and inbound SMS messages to a URL you choose. Use it when another system should hear about a registration, an answered call, a finished fax, or a text received by the Messages app.

You can store a subscription in the database, the same way FusionPBX API Manager stores API events. You can also keep the older `/etc/fusionpbx/api.conf` blocks. The worker reads both.

## Save a subscription in the database

`POST /app/api/7/api_events` creates the subscription. The row can include `api_event_headers`.

```json
{
  "api_events": [
    {
      "api_event_uuid": "EVENT_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "api_event_name": "CHANNEL_ANSWER",
      "api_event_subclass": "",
      "api_event_url": "https://hooks.example.com/calls",
      "api_event_http_method": "POST",
      "api_event_content_type": "application/json",
      "api_event_http_auth_method": "basic",
      "api_event_http_auth_username": "hook-user",
      "api_event_http_auth_password": "hook-password",
      "api_event_enabled": "true",
      "api_event_description": "Answered calls",
      "api_event_headers": [
        {
          "api_event_header_uuid": "HEADER_UUID",
          "api_event_uuid": "EVENT_UUID",
          "event_header_key": "X-Hook-Source",
          "event_header_value": "fusionpbx",
          "event_header_enabled": "true"
        }
      ]
    }
  ]
}
```

| Field | Meaning |
| --- | --- |
| `api_event_name` | The FreeSWITCH event name, such as `CHANNEL_ANSWER` or `CUSTOM`. |
| `api_event_subclass` | The subclass for a `CUSTOM` event. Leave it empty for other events. |
| `api_event_url` | The address that receives the event. |
| `domain_uuid` | Send the event when it belongs to this domain. A null domain sends every match. |
| `api_event_http_method` | `POST` by default. `GET`, `PUT`, and `PATCH` also work. |
| `api_event_content_type` | `application/json` by default. Use `application/x-www-form-urlencoded` for form fields. |
| `api_event_content_template` | Optional body. `{Event-Name}` and `${Caller-Context}` are replaced with event fields. |
| `api_event_http_auth_username` | HTTP auth user. The worker sends HTTP basic auth when this is set. |
| `api_event_http_auth_password` | HTTP auth password. Reads omit this field. |
| `api_event_enabled` | `true` or empty sends the event. `false` skips the subscription. |

List, change, and delete subscriptions with the same table URLs:

```text
GET /app/api/7/api_events?key=YOUR_API_KEY
GET /app/api/7/api_events/EVENT_UUID?key=YOUR_API_KEY
DELETE /app/api/7/api_events/EVENT_UUID?key=YOUR_API_KEY
```

Permissions are `api_event_view`, `api_event_add`, `api_event_edit`, and `api_event_delete`. Header rows use `api_event_header_view`, `api_event_header_add`, `api_event_header_edit`, and `api_event_header_delete`.

A domain key reads and writes subscriptions in its own domain. Leave `domain_uuid` off those calls.

The API creates `v_api_events` and `v_api_event_headers` when they are missing. A PBX that already has the API Manager tables keeps those tables.

## Save a subscription in api.conf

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

An inbound SMS uses `event_name` `CUSTOM` and `event_subclass` `messages::inbound`. The worker watches `v_messages` for new inbound rows. The carrier post to `/app/messages/index.php` does not create a FreeSWITCH event, so this subscription is the webhook for a received text.

```ini
event.2.event_name = 'CUSTOM'
event.2.event_subclass = 'messages::inbound'
event.2.url = 'https://hooks.example.com/sms'
event.2.domain_name = 'pbx.example.com'
```

The JSON body includes `message_uuid`, `message_from`, `message_to`, `message_text`, `message_type`, and `domain_name`. The same subscription works as an `api_events` row.

A domain key cannot edit this file. Use `api_events` when the customer should manage the subscription.

## Start the worker

```bash
fusionpbx-api-webhooks
```

The worker connects to the FreeSWITCH event socket and watches every event. It also checks `v_messages` about every 2 seconds for new inbound SMS rows. On the first start it records the newest inbound message and does not resend older texts. Later starts continue from that saved position.

It reloads database subscriptions and `api.conf` on each SMS check. A new database subscription starts matching without a worker restart.

If the event socket is down, the worker keeps checking inbound SMS and retries the socket.

When an event matches a subscription, the worker sends it to the URL. The default body is a JSON object of event fields. Field names are the FreeSWITCH names, such as `Event-Name` and `Caller-Caller-ID-Number`.

Your URL should return a success status. The worker does not retry a failed delivery.
