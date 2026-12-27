-- A weekly report. Our code counts, an agent at Sarvam writes the words and makes the file, our code checks it.
create table report (
  id serial primary key, tenant int not null references tenant on delete cascade,
  first_day date not null, last_day date not null,
  asked_by int,                                    -- empty: it started by itself on a Monday
  state text not null default 'waiting' check (state in ('waiting','making','ready','failed')),
  figures jsonb not null, look jsonb not null,     -- as they were when it was asked for
  tries int not null default 0, since timestamptz,     -- since: when this try began
  session text, turn text,
  pdf bytea, created_at timestamptz not null default now(), done_at timestamptz,
  check ((state = 'ready') = (pdf is not null)),
  foreign key (asked_by, tenant) references person (id, tenant));
create unique index report_one_at_a_time on report (tenant) where state in ('waiting','making');
-- What a place wants on its reports, where that differs from its own logo and colours in the app.
create table report_look (
  tenant int primary key references tenant on delete cascade,
  name text, line text, colour text, logo bytea, weekly boolean not null default false);
select own_rows('report'), own_rows('report_look');
-- The worker serves every place, and may see only which reports are not done yet.
create function reports_to_do() returns table (tenant int, id int) language sql security definer set search_path = public as
  $$ select r.tenant, r.id from report r where r.state in ('waiting','making') order by r.id $$;
