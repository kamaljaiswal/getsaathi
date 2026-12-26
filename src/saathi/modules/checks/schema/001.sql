-- One walk around the place to see that what is on record is really there. One at a time.
create table asset_check (
  id serial primary key, tenant int not null references tenant on delete cascade,
  place text, category text,                       -- what was chosen; both empty: everything
  started_by int not null, started_at timestamptz not null default now(), ended_at timestamptz,
  unique (id, tenant),
  foreign key (started_by, tenant) references person (id, tenant));
create unique index asset_check_open on asset_check (tenant) where ended_at is null;
-- What the record said when the check began, and what was found. Later changes to the record do not change it.
create table check_line (
  id serial primary key, tenant int not null references tenant on delete cascade,
  round int not null, asset int not null,
  tag text not null, name text not null, place text, category text, keeper text,
  found text check (found in ('here','moved','missing','damaged')),        -- empty: nobody looked yet
  note text,                                       -- moved: where to. damaged: what is wrong
  seen_by int, seen_at timestamptz, settled_by int, settled_at timestamptz,      -- settled: an admin has put it right
  unique (round, asset),
  check ((found is null) = (seen_at is null)),
  foreign key (round, tenant) references asset_check (id, tenant) on delete cascade,
  foreign key (asset, tenant) references asset (id, tenant) on delete cascade,
  foreign key (seen_by, tenant) references person (id, tenant),
  foreign key (settled_by, tenant) references person (id, tenant));
create index check_line_asset on check_line (asset, seen_at desc) where found is not null;
select own_rows('asset_check'), own_rows('check_line');
