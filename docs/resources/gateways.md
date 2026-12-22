# Gateways

A gateway is the connection to a SIP provider. Outbound calls and many inbound calls use it.

Permissions are `gateway_view`, `gateway_add`, `gateway_edit`, and `gateway_delete`. Starting or stopping a gateway needs the `gateway` permission.

## List gateways

```text
GET /app/api/7/gateways?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

## Create a gateway

```json
{
  "gateways": [
    {
      "gateway_uuid": "GATEWAY_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "gateway": "carrier",
      "username": "15559998888",
      "password": "PROVIDER_PASSWORD",
      "proxy": "sip.provider.example",
      "register": "true",
      "expire_seconds": "800",
      "retry_seconds": "30",
      "context": "public",
      "profile": "external",
      "enabled": "true",
      "description": "Primary carrier"
    }
  ]
}
```

Send `enabled` and `register` as `"true"` or `"false"`.

After you save the gateway, rescan the profile so FreeSWITCH loads it:

```text
GET /app/api/7/sofia_profile_rescan?key=YOUR_API_KEY&profile=external
```

## Start or stop a gateway

Use the gateway UUID as `name`:

```text
GET /app/api/7/gateway?key=YOUR_API_KEY&name=GATEWAY_UUID&action=start&profile=external
```

Set `action` to `stop` to stop the gateway.

## Delete a gateway

```text
DELETE /app/api/7/gateways/GATEWAY_UUID?key=YOUR_API_KEY
```
