# FusionPBX API

Use this API to read and change FusionPBX data from another program. A phone extension, a user, a gateway, and a call recording are all reachable over HTTPS.

You send a request to `/app/api/7/`. You include an API key. The API returns JSON.

## Choose the docs for the key

A superadmin key can work across every domain. Start with the pages below.

A customer key should stay in that customer's domain. Start with [API for one domain](domain/index.md). Those pages omit `domain_uuid`, list the permissions to grant, and name the calls a customer key should not make.

## Make your first request

1. In FusionPBX, open the user that should call the API.
2. Generate an API key for that user and save the user.
3. Replace the host and key in this command, then run it:

```bash
curl "https://pbx.example.com/app/api/7/extensions?key=YOUR_API_KEY"
```

You should get a JSON object. The `extensions` array holds the extensions for that user's domain.

```json
{
  "extensions": [
    {
      "extension": "1001",
      "enabled": "true"
    }
  ]
}
```

If the key is missing or wrong, the API returns HTTP 401.

## Where to go next

Read these in order if you are new to the API:

1. [Your first request](first-request.md) shows list, create, change, and delete.
2. [Authentication](auth.md) explains the key and permissions.
3. [Finding and filtering rows](query.md) explains domains, fields, and limits.

Then open the page for the thing you want to change:

- [Extensions](resources/extensions.md)
- [Domains](resources/domains.md)
- [Settings](resources/settings.md)
- [Users](resources/users.md)
- [Voicemails](resources/voicemails.md)
- [Destinations](resources/destinations.md)
- [Destination catalog](resources/destination_catalog.md)
- [Devices](resources/devices.md)
- [Gateways](resources/gateways.md)
- [Dialplans](resources/dialplans.md)
- [IVR menus](resources/ivr_menus.md)
- [Ring groups](resources/ring_groups.md)
- [Time conditions](resources/time_conditions.md)
- [Call flows](resources/call_flows.md)
- [Call centers](resources/call_centers.md)
- [Campaigns](resources/campaigns.md)
- [Fax](resources/fax.md)
- [Call history](resources/xml_cdr.md)
- [Call recordings](resources/call_recordings.md)
- [Conferences](resources/conferences.md)
- [Audio files](resources/media.md)

Other pages:

- [API for one domain](domain/index.md) covers a customer key that should stay in one domain.
- [Plugins](plugins.md) covers actions that are not table rows, such as provisioning a phone, placing a call, or hanging up a call.
- [Webhooks](webhooks.md) covers sending switch events and inbound SMS to your own URL.
- [Breaking changes](breaking-changes.md) lists permission and domain checks that older builds did not enforce.
- [Install](install.md) covers putting this API on a PBX.

## How a request is built

Every URL starts with `/app/api/7/`. The next part is the name of a table or a plugin.

| You want to | Method | URL |
| --- | --- | --- |
| List rows | `GET` | `/app/api/7/extensions` |
| Read one row | `GET` | `/app/api/7/extensions/{uuid}` |
| Create or update rows | `POST` | `/app/api/7/extensions` |
| Delete one row | `DELETE` | `/app/api/7/extensions/{uuid}` |

The table name in the URL drops the `v_` prefix. The database table `v_extensions` is `/app/api/7/extensions`.

Any FusionPBX table works this way. The pages above cover the tables people use most, and they show the extra behavior those tables have.
