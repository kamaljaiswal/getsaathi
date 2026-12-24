create table vendor (
  id serial primary key, tenant int not null references tenant on delete cascade,
  name text not null, address text, language text not null default 'en',
  messages_ok_at timestamptz, calls_ok_at timestamptz,        -- when they agreed; empty means no
  unique (id, tenant), check (messages_ok_at is null or address is not null));
create unique index vendor_name on vendor (tenant, lower(name));
select own_rows('vendor');
create function vendor_at(p text) returns setof vendor language sql security definer set search_path = public as
  $$ select * from vendor where address = p $$;
