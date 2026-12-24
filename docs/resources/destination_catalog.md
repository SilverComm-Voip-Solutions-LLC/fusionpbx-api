# Destination catalog

`get_destinations` is the list a routing form uses when a person picks where a call should go. The same call still returns the short `destinations` array. It also returns `groups`, which match the FusionPBX application dropdown and the matching-object dropdown.

Permission: `get_destinations`.

## Read the catalog

```text
GET /app/api/7/get_destinations?key=YOUR_API_KEY
```

Leave `domain_uuid` off to use the API user's domain. A foreign `domain_uuid` needs `domain_view`.

The response keeps the original list:

```json
{
  "destinations": [
    {"type": "extension", "destination": "1001", "name": "Alex Rivera"},
    {"type": "ring_group", "destination": "3000", "name": "Sales"}
  ],
  "domain_name": "pbx.example.com",
  "select": "dialplan",
  "groups": [
    {
      "name": "ring_groups",
      "label": "Ring Groups",
      "items": [
        {
          "uuid": "RING_GROUP_UUID",
          "name": "Sales",
          "extension": "3000",
          "label": "3000 Sales",
          "action": "transfer:3000 XML pbx.example.com"
        }
      ]
    }
  ]
}
```

Use `groups` for the two dropdowns:

1. Fill the first dropdown from each group's `label`.
2. When that group is chosen, fill the second dropdown from `items`.
3. Save the selected item's `action`.

Empty groups are omitted. Disabled extensions, IVR menus, ring groups, and similar rows are omitted.

## Choose the action template

`select` chooses the action string. The default is `dialplan`.

| `select` | Use it when you are saving |
| --- | --- |
| `dialplan` | An inbound number, a ring-group timeout, a time condition, or an IVR exit action |
| `ivr` | An IVR menu key option |

```text
GET /app/api/7/get_destinations?key=YOUR_API_KEY&select=ivr
```

The same ring group then uses `menu-exec-app:transfer 3000 XML pbx.example.com`. `select=ivr` also adds IVR submenu rows and the top, back, and exit actions.

`type` still filters only the short `destinations` list. `type=ivr` returns IVR menus in that list. `type=dialplan` leaves IVR menus out of that list. `groups` stays the full catalog.

Add `group=ring_groups` to return one group. The short `destinations` list stays unchanged.

## Save a selected action

Split `action` on the first colon.

An inbound number stores the left side in `destination_app` and the right side in `destination_data`. Keep sending the matching dialplan XML, as [Destinations](destinations.md) describes.

An IVR option stores the left side in `ivr_menu_option_action` and the right side in `ivr_menu_option_param`. For `menu-exec-app:transfer 1001 XML pbx.example.com`, the action is `menu-exec-app` and the param is `transfer 1001 XML pbx.example.com`.

A ring-group timeout stores the left side in `ring_group_timeout_app` and the right side in `ring_group_timeout_data`.

To show the current value, join the stored app and data with a colon and match that string to `items[].action`.

## Groups

| `name` | What the second dropdown lists |
| --- | --- |
| `extensions` | Enabled extensions. A number alias is used when it is set |
| `call_groups` | Call group names on those extensions |
| `voicemails` | Enabled mailboxes, routed as `*99` plus the mailbox id |
| `ivr_menus` | Enabled IVR menus |
| `ivr_menus_sub` | The same menus as IVR submenus. Present when `select=ivr` |
| `ivr_menus_other` | Top, back, and exit. Present when `select=ivr` |
| `ring_groups` | Enabled ring groups |
| `call_flows` | Call flow extensions and feature codes |
| `time_conditions` | Enabled time-condition dialplans |
| `call_centers` | Call center queues |
| `conferences` | Enabled conferences |
| `conference_centers` | Enabled conference centers |
| `fax` | Fax extensions |
| `fifo` | Enabled FIFO queues |
| `recordings` | Domain recordings, played with `streamfile.lua` |
| `playback` | The same recordings, played with `playback` |
| `phrases` | Enabled phrases |
| `bridges` | Enabled bridges |
| `destinations` | Enabled outbound and local numbers |
| `dialplans` | Dialplans marked as destinations |
| `tones` | Tone streams |
| `other` | Check voicemail, company directory, hangup, and record |
