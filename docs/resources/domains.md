# Domains

`GET /app/api/7/domains` lists domains. A caller with `domain_view` sees every domain.

`POST /app/api/7/domains` inserts or updates domain rows.

After a new domain exists, `GET /app/api/7/upgrade?domain_uuid=` copies dialplan templates whose `domain_uuid` is null onto that domain and replaces `${domain_name}` with the domain name.

Required permissions are `domain_view`, `domain_add`, `domain_edit`, and `upgrade`.
