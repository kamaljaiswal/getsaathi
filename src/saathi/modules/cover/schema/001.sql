create table contract (
  id serial primary key, tenant int not null references tenant on delete cascade,
  asset int not null, vendor int not null, kind text not null check (kind in ('warranty','amc')),
  starts date, ends date not null, check (starts <= ends),
  parts jsonb not null default '{}',              -- {"motor": true, "belt": false}
  covers_rest boolean, exclusions text,           -- covers_rest empty: the paper does not say
  unique (id, tenant),
  foreign key (asset, tenant) references asset (id, tenant) on delete cascade,
  foreign key (vendor, tenant) references vendor (id, tenant));
create index contract_asset on contract (asset, ends desc);
create table renewal (
  id serial primary key, tenant int not null references tenant on delete cascade,
  contract int not null, asked_by int not null, asked_at timestamptz not null default now(), answer text,
  foreign key (contract, tenant) references contract (id, tenant) on delete cascade,
  foreign key (asked_by, tenant) references person (id, tenant));
select own_rows('contract'), own_rows('renewal');
