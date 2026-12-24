create table asset (
  id serial primary key, tenant int not null references tenant on delete cascade,
  tag text not null, name text not null, place text, also_called text[] not null default '{}',
  unique (id, tenant));
create unique index asset_tag on asset (tenant, upper(tag));
select own_rows('asset');
