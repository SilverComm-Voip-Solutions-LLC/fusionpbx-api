# Users

A user is a login for FusionPBX. The API key also belongs to a user.

Permissions are `user_view`, `user_add`, `user_edit`, and `user_delete`. Reading every domain needs `user_all`.

## List users

```text
GET /app/api/7/users?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```

The response omits `password`, `salt`, and `user_totp_secret`. It includes `api_key` only when the caller has the `api_key` permission. Send a new password hash on `POST` when you need to set a password.

Only a superadmin can change a superadmin user. Assigning a group needs `user_group_add`, and the group level must be less than or equal to the caller's level.

## Create a user

Send the password already hashed. You can include settings in the same row.

```json
{
  "users": [
    {
      "user_uuid": "USER_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "username": "alex",
      "password": "PASSWORD_HASH",
      "user_email": "alex@example.com",
      "user_enabled": "true",
      "user_settings": [
        {
          "user_setting_uuid": "SETTING_UUID",
          "domain_uuid": "DOMAIN_UUID",
          "user_uuid": "USER_UUID",
          "user_setting_category": "domain",
          "user_setting_subcategory": "language",
          "user_setting_name": "code",
          "user_setting_value": "en-us",
          "user_setting_enabled": "true"
        }
      ]
    }
  ]
}
```

## Change an email address

Send the UUID and the fields you want to change. Other columns stay as they are.

```json
{
  "users": [
    {
      "user_uuid": "USER_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "user_email": "alex@example.com"
    }
  ]
}
```

## Assign a user to an extension

Write the link through `extension_users`:

```json
{
  "extension_users": [
    {
      "extension_user_uuid": "LINK_UUID",
      "domain_uuid": "DOMAIN_UUID",
      "extension_uuid": "EXTENSION_UUID",
      "user_uuid": "USER_UUID"
    }
  ]
}
```

## Delete a user

```text
DELETE /app/api/7/users/USER_UUID?key=YOUR_API_KEY&domain_uuid=DOMAIN_UUID
```
