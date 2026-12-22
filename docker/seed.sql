insert into v_domains (domain_uuid, domain_name, domain_enabled, domain_description)
values ('11111111-1111-1111-1111-111111111111', 'verify.local', true, 'verification domain');

insert into v_users (user_uuid, domain_uuid, username, user_enabled, api_key)
values (
  '22222222-2222-2222-2222-222222222222',
  '11111111-1111-1111-1111-111111111111',
  'api',
  true,
  'verify-api-key-32-characters-ok'
);

insert into v_user_groups (user_group_uuid, domain_uuid, group_name, user_uuid)
values (
  '33333333-3333-3333-3333-333333333333',
  '11111111-1111-1111-1111-111111111111',
  'superadmin',
  '22222222-2222-2222-2222-222222222222'
);

insert into v_dialplans (
  dialplan_uuid, domain_uuid, dialplan_context, dialplan_name, dialplan_number,
  dialplan_xml, dialplan_order, dialplan_enabled
) values (
  '44444444-4444-4444-4444-444444444444',
  null,
  '${domain_name}',
  'local_extension',
  null,
  '<extension name="local_extension"><condition field="destination_number" expression="^(.*)$"/></extension>',
  100,
  true
);
