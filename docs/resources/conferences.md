# Conferences

`GET /app/api/7/conferences` lists conference rows.

`GET /app/api/7/conference_centers` lists conference centers. Each row includes `conference_rooms`.

`POST` on those paths inserts or updates rows.

Live conference control uses `GET /app/api/7/conference`. Permission: `conference_view`.

| Parameter | Use |
| --- | --- |
| `action` | `list`, `json_list`, `count`, `lock`, `unlock`, `mute`, `unmute`, `kick`, `deaf`, `undeaf`, and the other conference actions. |
| `name` | Conference name. |
| `sub_action` | `all`, `last`, or `non_moderator`. |
| `member_id` | Member id from the conference list. |
