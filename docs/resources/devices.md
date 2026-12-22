# Devices

`GET /app/api/7/devices` lists devices. Each row includes `device_lines`, `device_keys`, and `device_settings`.

The MAC column is `device_address`. Reads also include `device_mac_address` with the same value. Writes accept either name.

`GET /app/api/7/devices/{device_uuid}` returns a one-item array. A caller with `domain_view` can omit `domain_uuid`.

`POST /app/api/7/devices` inserts or updates a device. A new UUID whose MAC already exists in the domain updates the existing device.

`POST /app/api/7/device_lines` and `POST /app/api/7/device_settings` write those rows directly.
