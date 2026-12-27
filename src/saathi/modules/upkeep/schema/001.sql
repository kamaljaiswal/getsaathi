-- Regular service of a thing: how often and when next. `every` empty: it was stopped.
create table service_plan (
  id serial primary key, tenant int not null references tenant on delete cascade,
  asset int not null unique, every int check (every between 1 and 60), due date,
  check ((every is null) = (due is null)),
  foreign key (asset, tenant) references asset (id, tenant) on delete cascade);
create table service_done (
  id serial primary key, tenant int not null references tenant on delete cascade,
  asset int not null, done_on date not null, done_by int,
  unique (asset, done_on),
  foreign key (asset, tenant) references asset (id, tenant) on delete cascade,
  foreign key (done_by, tenant) references person (id, tenant));
select own_rows('service_plan'), own_rows('service_done');
