# Devices

A device is a desk phone or another provisioned endpoint. The MAC address identifies the phone. Lines on the device point at extensions.

Permissions are `device_view`, `device_add`, `device_edit`, and `device_delete`.

## List devices

```text
GET /app/api/7/devices?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

Each device includes `device_lines`, `device_keys`, and `device_settings`.

## Read one device

```text
GET /app/api/7/devices/DEVICE_UUID?key=YOUR_API_KEY
```

Omit `domain_uuid` to read a device in the API user's domain. The response is an array with one device. A device in another domain needs `domain_view` or `device_all`.

The MAC address is stored in `device_address`. The response also includes `device_mac_address` with the same value. A write can send either name.

## Create or update a device

```json
{
  "devices": [
    {
      "device_uuid": "DEVICE_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "device_address": "001122334455",
      "device_label": "Front desk",
      "device_enabled": "true",
      "device_lines": [
        {
          "device_line_uuid": "LINE_UUID",
          "device_uuid": "DEVICE_UUID",
          "domain_uuid": "DOMAIN_UUID",
          "line_number": "1",
          "user_id": "1001",
          "auth_id": "1001",
          "enabled": "true"
        }
      ]
    }
  ]
}
```

If you send a new UUID for a MAC that already exists in the domain, the API updates the existing device.

## Read lines and settings

```text
GET /app/api/7/device_lines?key=YOUR_API_KEY&device_uuid=DEVICE_UUID
GET /app/api/7/device_settings?key=YOUR_API_KEY&device_uuid=DEVICE_UUID&domain_uuid=DOMAIN_UUID
```

You can also filter lines by `domain_uuid`.

## Delete a device or a line

```text
DELETE /app/api/7/devices/DEVICE_UUID?key=YOUR_API_KEY
DELETE /app/api/7/device_lines/LINE_UUID?key=YOUR_API_KEY
```

Omit `domain_uuid` on delete to remove a row in the API user's domain.

## Provision or reboot the phone

```text
GET /app/api/7/device_provision?key=YOUR_API_KEY&device_uuid=DEVICE_UUID
GET /app/api/7/device_reboot?key=YOUR_API_KEY&device_uuid=DEVICE_UUID
```

[Plugins](../plugins.md) lists the other ways to name the phone.
