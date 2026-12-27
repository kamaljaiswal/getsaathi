-- What the admin was last told of the date in `due`, and whether that message arrived.
alter table service_plan add column told text check (told in ('soon', 'overdue')),
  add column reached boolean not null default true;
