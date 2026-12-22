# Install

1. Install the package on the PBX host.
2. Point the service at `/etc/fusionpbx/config.conf`.
3. Bind uvicorn to `127.0.0.1:8089`.
4. Add an nginx location that proxies `/app/api/7/` to that port.
5. Reload nginx.

The process user needs read access to PostgreSQL and write access to `/var/cache/fusionpbx`.

FreeSWITCH ESL must accept local connections on the port in `event_socket.conf.xml`.
