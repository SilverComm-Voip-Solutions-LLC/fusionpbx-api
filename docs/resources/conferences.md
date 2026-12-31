# Conferences

Conference rooms are stored as table rows. A conference that is happening right now is controlled with the `conference` plugin.

## Saved conferences

```text
GET /app/api/7/conferences?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
GET /app/api/7/conference_centers?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

A conference center row includes `conference_rooms`. Create or update these rows with `POST`. Set `write_dialplan` to a truthy value when the API should write the linked dialplan and `dialplan_xml`. If `write_dialplan` is missing or falsy, write the dialplan yourself.

## Control a live conference

Listing needs `conference_interactive_view`. Other actions need the matching `conference_interactive_*` permission.

List active conferences:

```text
GET /app/api/7/conference?key=YOUR_API_KEY&action=list
```

Use `action=json_list` when you want JSON. Use `action=count` to count conferences.

Lock or unlock a room:

```text
GET /app/api/7/conference?key=YOUR_API_KEY&action=lock&name=200@pbx.example.com
GET /app/api/7/conference?key=YOUR_API_KEY&action=unlock&name=200@pbx.example.com
```

Mute, unmute, kick, deaf, or undeaf a member. Pass `member_id` from the conference list:

```text
GET /app/api/7/conference?key=YOUR_API_KEY&action=mute&name=200@pbx.example.com&member_id=MEMBER_ID
```

To apply the action to a group, pass `sub_action` instead of `member_id`. `sub_action` can be `all`, `last`, or `non_moderator`.

Other actions include `tmute`, `vmute`, `unvmute`, and `energy`.
