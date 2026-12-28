# Install the API

Install this API on the same host as FusionPBX. nginx keeps serving the rest of the site. Only `/app/api/7/` moves to this service.

## Before you start

You need:

- Python 3.11 or newer
- the FusionPBX PostgreSQL database
- read and write access to `/var/cache/fusionpbx`
- FreeSWITCH event socket access on the local host, for plugins that talk to the switch

The service reads database settings from `/etc/fusionpbx/config.conf`.

`upgrade` reads the default dialplan templates from `/var/www/fusionpbx`. Set `FUSIONPBX_API_FUSIONPBX_DIR` if FusionPBX lives somewhere else.

## Install the package

From the project directory:

```bash
python3 -m pip install .
```

That installs two commands:

- `fusionpbx-api` serves the HTTP API
- `fusionpbx-api-webhooks` sends switch events to webhook URLs

## Run the API

The sample unit file is `deploy/fusionpbx-api.service`. It runs the API as `www-data` on `127.0.0.1:8089`.

```bash
sudo cp deploy/fusionpbx-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now fusionpbx-api
```

Check that the service answers:

```bash
curl "http://127.0.0.1:8089/health"
```

You should see `{"status":"ok"}`.

## Send API traffic to the service

Copy the nginx snippet into the FusionPBX server block:

```bash
sudo cp deploy/nginx-fusionpbx-api.conf /etc/nginx/snippets/fusionpbx-api.conf
```

Include that snippet in the site config, then reload nginx:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

The snippet is:

```nginx
location ^~ /app/api/7/ {
    proxy_pass http://127.0.0.1:8089;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

After the reload, call the public host:

```bash
curl "https://pbx.example.com/app/api/7/domains?key=YOUR_API_KEY"
```

## Start webhooks

Start the worker after the API can reach the database. [Webhooks](webhooks.md) shows database subscriptions and the optional `api.conf` file.

```bash
fusionpbx-api-webhooks
```

Keep `/etc/fusionpbx/api.conf` if this PBX already uses those numbered event blocks. New subscriptions can be rows in `api_events`.

Run the worker under systemd if you want it to stay up after logout.
