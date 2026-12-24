create table person (
  id serial primary key, tenant int not null references tenant on delete cascade,
  name text not null, role text not null check (role in ('staff','manager')),
  address text unique, language text not null default 'en', active boolean not null default true,
  unique (id, tenant));
select own_rows('person');
-- Who is writing is asked before the tenant is known, so row-level security would hide everyone.
create function person_at(p text) returns setof person language sql security definer set search_path = public as
  $$ select * from person where address = p and active $$;
