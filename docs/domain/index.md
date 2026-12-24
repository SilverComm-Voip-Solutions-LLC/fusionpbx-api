# API for one domain

Use these pages when the key belongs to a customer, and that customer should work in their own domain.

The same `/app/api/7/` URLs serve a superadmin key and a domain key. The difference is the user behind the key. A user in the `superadmin` group can reach every domain. A user without `domain_view` reads and writes the domain stored on that user.

FusionPBX assigns `domain_view` to `superadmin` by default. The default `admin` group does not receive it. A domain administrator can manage their tenant in the web interface without seeing the other tenants. The API follows that same user and group model.

## What a domain key can do

Leave `domain_uuid` off the URL. The API uses the domain of the user who owns the key.

With the matching table permissions, that key can:

- List, create, change, and delete extensions, users, devices, and voicemail boxes in that domain.
- Ask a phone to fetch its config, and reboot a registered phone.
- Route inbound numbers with destinations, IVR menus, ring groups, call flows, and dialplans.
- Read call history for the domain, and download recordings, voicemail messages, and faxes.
- See which phones in the domain are registered, and see active calls in that domain.
- Place a call, and hang up a call in that domain, when the group has those permissions.
- Read SMS stored by the Messages app, and send an SMS with `message_send`.
- Save a webhook URL that receives events for that domain, including inbound SMS.
- Download IVR recordings and voicemail greetings.
- Read and change domain settings, when the group has the `domain_setting_*` permissions.

[Your first domain request](first-request.md) lists extensions with a domain key.

## What a domain key should not do

Some calls change the whole PBX. Do not give a customer key those permissions.

[What a domain key cannot do](limits.md) lists those calls, and the official actions this API does not offer yet.

## Several domains, one customer

A FusionPBX user belongs to one domain. A customer who owns three domains needs one API user, and one key, in each domain.

`domain_view` is not a list of allowed domains. A key with `domain_view` can ask for any one domain. Reading every domain needs the table permission that ends in `_all`.

## Where to go next

1. [Your first domain request](first-request.md) shows a list, a create, and a delete with no `domain_uuid`.
2. [Give a customer a key](permissions.md) shows the user, group, and permissions to assign.
3. Then open the task page:
   - [People and phones](people-and-phones.md)
   - [Inbound routing](call-routing.md)
   - [Call history and files](history-and-files.md)
   - [Live phones and calls](live-calls.md)
4. [What a domain key cannot do](limits.md) covers the boundary.
5. [Breaking changes](../breaking-changes.md) lists the checks that changed.

The [full API docs](../index.md) describe every table URL and plugin. Use those pages for request shape, filters, and nested rows. The domain pages say which of those calls a customer key should make.
