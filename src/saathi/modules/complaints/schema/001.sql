create table complaint (
  id serial primary key, tenant int not null references tenant on delete cascade,
  asset int not null, problem text not null, part text, raised_by int not null,
  also int[] not null default '{}',                -- others who reported the same thing
  vendor int, contract int, covered boolean,       -- covered empty: not known
  status text not null default 'open'
    check (status in ('open','told','visit','refused','fixed','closed','cancelled')),
  visit_day date, came_asked_on date, amount numeric(12,2) check (amount >= 0),
  created_at timestamptz not null default now(), told_at timestamptz, closed_at timestamptz,
  check (status <> 'visit' or visit_day is not null),
  unique (id, tenant),
  foreign key (asset, tenant) references asset (id, tenant) on delete cascade,
  foreign key (raised_by, tenant) references person (id, tenant),
  foreign key (vendor, tenant) references vendor (id, tenant),
  foreign key (contract, tenant) references contract (id, tenant));
create index complaint_open on complaint (tenant, asset) where status not in ('closed','cancelled');
select own_rows('complaint');
