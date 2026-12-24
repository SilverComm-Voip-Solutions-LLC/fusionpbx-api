# IVR menus

An IVR menu answers a call and waits for the caller to press a key. Each key is an option on the menu. Read [Destination catalog](destination_catalog.md) with `select=ivr` to fill the option action dropdown.

Permissions are `ivr_menu_view`, `ivr_menu_add`, `ivr_menu_edit`, and `ivr_menu_delete`.

## List menus

```text
GET /app/api/7/ivr_menus?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

Each menu includes `ivr_menu_options`.

## Create or update a menu

```json
{
  "ivr_menus": [
    {
      "ivr_menu_uuid": "IVR_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "ivr_menu_name": "Main menu",
      "ivr_menu_extension": "2000",
      "ivr_menu_context": "pbx.example.com",
      "ivr_menu_enabled": "true",
      "ivr_menu_options": [
        {
          "ivr_menu_option_uuid": "OPTION_UUID",
          "domain_uuid": "DOMAIN_UUID",
          "ivr_menu_uuid": "IVR_UUID",
          "ivr_menu_option_digits": "1",
          "ivr_menu_option_action": "menu-exec-app",
          "ivr_menu_option_param": "transfer 1001 XML pbx.example.com",
          "ivr_menu_option_enabled": "true"
        }
      ]
    }
  ]
}
```

## Delete a menu

```text
DELETE /app/api/7/ivr_menus/IVR_UUID?key=YOUR_API_KEY
```

The delete also removes the menu options. The API clears the IVR cache for that menu.
