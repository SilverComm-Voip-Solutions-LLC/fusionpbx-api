# Breaking changes

These changes tighten permission and domain checks. A superadmin key keeps the same table URLs. A domain key, and some older plugin permissions, behave differently.

## API keys

A key must be longer than 30 characters. A shorter key returns HTTP 401.

A disabled user cannot use a key, and `api_key` does not return or create a key for that user.

A group permission counts only when `permission_assigned` is `true`, and the permission row is global or belongs to the user's domain.

## Domain scope

Leave `domain_uuid` off a request to stay in the key user's domain. `domain_view` no longer opens every row when `domain_uuid` is omitted.

`domain_uuid=all` needs the table permission that ends in `_all`. `extension_all` lists extensions from every domain. `domain_view` alone does not.

A request for one other domain still needs `domain_view`.

`domain_edit` and `domain_add` change the `domains` table. They do not let a key write another tenant's extensions.

If a write names another domain, and the key cannot use that domain, the API returns HTTP 403. Earlier builds ignored the foreign `domain_uuid` and saved the row in the key user's domain.

A `POST` that reuses another domain's row UUID returns HTTP 404. The API does not move that row, and it does not return the stored row.

## Secrets

User reads omit `password`, `salt`, and `user_totp_secret`. They omit `api_key` unless the caller has the `api_key` permission.

Webhook reads omit `api_event_http_auth_password`.

`show_extensions` omits the SIP `password`.

## Users and groups

Only a superadmin can edit a superadmin account or assign the `superadmin` group.

A caller can assign a group only when that group's level is less than or equal to the caller's level.

## Call history

`xml_cdr_view` without `xml_cdr_domain` returns calls for the extensions assigned to the key user. If that user has no assigned extension, the list is empty.

`xml_cdr_domain` returns the domain. `xml_cdr_all` is required to read every domain.

Recording download accepts `xml_cdr_recording_download` or `call_recording`. The file must sit under the recordings directory.

## Live calls and phones

`show_calls` and `show_channels` need `call_active_view`. A key without `call_active_all` sees the key user's domain.

`show_registrations` also accepts `registration_domain`. `registration_all` is required for every domain.

`hangup` and `uuid_kill` need `call_active_hangup`, `hangup`, or `uuid_kill`. The call must belong to the key user's domain unless the key has `call_active_all`.

`originate` rings `user/EXTENSION@DOMAIN` for an extension in the allowed domain.

Live conference actions need the matching `conference_interactive_*` permission. `conference_view` is the saved conference table permission.

## Upgrade

`GET /app/api/7/upgrade` with no `domain_uuid` seeds the key user's domain. Seeding every domain needs `domain_view`.

## Files

A recording, voicemail, or fax path is read only when the resolved file is inside the configured media directory.
