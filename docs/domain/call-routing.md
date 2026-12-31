# Inbound routing

A domain key can change where calls go inside its own domain. Omit `domain_uuid` on these calls.

An inbound phone number is a destination plus a dialplan. After you save a destination, an extension, an IVR menu, a ring group, or a dialplan, this API clears the related dialplan cache.

## See where a call can go

`get_destinations` returns extensions, IVR menus, ring groups, call flows, and conferences in a domain. The same response includes `groups`, which fill the application dropdown and the matching-object dropdown.

```text
GET /app/api/7/get_destinations?key=YOUR_API_KEY
```

Leave `domain_uuid` off. A foreign `domain_uuid` needs `domain_view`. Use `select=dialplan` for an inbound number or timeout. Use `select=ivr` for an IVR key option. Save the selected item's `action`. [Destination catalog](../resources/destination_catalog.md) shows the response and the fields to write.

The customer can also list each routing table directly.

## Inbound numbers

List destinations:

```text
GET /app/api/7/destinations?key=YOUR_API_KEY
```

Create or change a destination together with its dialplan. Use the same `dialplan_uuid` on both rows. [Destinations](../resources/destinations.md) shows the body. Put the real dialplan XML in `dialplan_xml`. The XML is what FreeSWITCH uses to send the call to an extension, an IVR menu, or a ring group.

To record calls on that number, set `destination_record` to `"true"`.

## IVR menus

```text
GET /app/api/7/ivr_menus?key=YOUR_API_KEY
```

Each menu includes `ivr_menu_options`. Write the menu and its options in one `POST`. Set `ivr_menu_context` to the domain name. [IVR menus](../resources/ivr_menus.md) shows the body.

## Ring groups

```text
GET /app/api/7/ring_groups?key=YOUR_API_KEY
```

Each ring group includes `ring_group_destinations`. Write the group and the extensions it rings in one `POST`. Set `ring_group_context` to the domain name. [Ring groups](../resources/ring_groups.md) shows the body.

## Call flows

A call flow is a day and night switch with its own extension.

```text
GET /app/api/7/call_flows?key=YOUR_API_KEY
```

Create or update a row with `POST /app/api/7/call_flows`. Set `write_dialplan` to `true` when the API should also write the linked dialplan. The permission names are `call_flow_view`, `call_flow_add`, `call_flow_edit`, and `call_flow_delete`. [Call flows](../resources/call_flows.md) lists the fields.

## Time conditions

A time condition is a dialplan. Use the time conditions resource:

```text
GET /app/api/7/time_conditions?key=YOUR_API_KEY
GET /app/api/7/time_conditions/DIALPLAN_UUID?key=YOUR_API_KEY
```

Set `write_dialplan` to `true` so the API writes the hours, destinations, details, and `dialplan_xml`. [Time conditions](../resources/time_conditions.md) lists the fields. Older clients can still write the dialplan through [Dialplans](../resources/dialplans.md).

A domain key should not receive `dialplan_global`. That permission adds the shared template rows that belong to no domain.

## Follow me

Follow-me rows are in `follow_me` and `follow_me_destinations`.

```text
GET /app/api/7/follow_me?key=YOUR_API_KEY
GET /app/api/7/follow_me_destinations?key=YOUR_API_KEY&follow_me_uuid=FOLLOW_ME_UUID
```

The extension row also stores the simpler forward-all, forward-busy, and forward-no-answer settings. [People and phones](people-and-phones.md) lists those fields.
