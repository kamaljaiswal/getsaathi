-- Photos that people sent. They go when their place goes. One that was of no use is emptied at once.
create table file (
  id serial primary key, tenant int not null references tenant on delete cascade,
  message text not null unique, photo bytea,
  job text, fields jsonb,                          -- the reader's job and what it read: a message handled again is not paid for again
  created_at timestamptz not null default now());
select own_rows('file');
