# Gateways

`GET /app/api/7/gateways` lists gateways for a domain.

`GET /app/api/7/gateways/{gateway_uuid}` returns one gateway as a one-item array.

`POST /app/api/7/gateways` inserts or updates a gateway. Send `enabled` and `register` as the strings `true` and `false`.

Start or stop a gateway with `GET /app/api/7/gateway?name={gateway_uuid}&action=start&profile=external`. Use `action=stop` to stop it.
