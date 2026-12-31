# Call centers

Call center queues, agents, and tiers are database rows. The live state of those agents and queues comes from FreeSWITCH.

## Read the saved setup

```text
GET /app/api/7/call_center_queues?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
GET /app/api/7/call_center_agents?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
GET /app/api/7/call_center_tiers?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

| URL | Permission |
| --- | --- |
| `call_center_queues` | `call_center_queue_view` |
| `call_center_agents` | `call_center_agent_view` |
| `call_center_tiers` | `call_center_tier_view` |

A queue row includes its `call_center_tiers`.

Create or update these rows with `POST`, the same way as other tables. Set `write_dialplan` to a truthy value when the API should write the queue dialplan and `dialplan_xml`. If `write_dialplan` is missing or falsy, write the dialplan yourself.

## Read or change live state

Live commands use `callcenter_config`. The permission is `callcenter_config`.

List agents:

```text
GET /app/api/7/callcenter_config?key=YOUR_API_KEY&target=agent&action=list
```

Set an agent to Available:

```text
GET /app/api/7/callcenter_config?key=YOUR_API_KEY&target=agent&action=set&sub_action=status&agent_name=AGENT_UUID&status=Available
```

Set an agent to Logged Out by sending `status=Logged Out`.

List the callers waiting in a queue:

```text
GET /app/api/7/callcenter_config?key=YOUR_API_KEY&target=queue&action=list&sub_action=members&queue_name=300@pbx.example.com
```

List tiers:

```text
GET /app/api/7/callcenter_config?key=YOUR_API_KEY&target=tier&action=list
```

`target` is `agent`, `queue`, or `tier`. `action` is `list`, `add`, `del`, `reload`, `set`, or `get`.
