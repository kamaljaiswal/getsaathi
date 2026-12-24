alter default privileges in schema public grant usage on sequences to saathi_app;   -- first: without it nothing can be saved
create table tenant (
  id serial primary key, name text not null,
  timezone text not null default 'Asia/Kolkata',
  visitor text unique,                 -- set for a web visitor's own copy of a sample place
  expires_at timestamptz);
create table inbound (
  id text primary key, seq bigserial, sender text not null, payload jsonb not null,
  attempts int not null default 0, created_at timestamptz not null default now(), processed_at timestamptz);
create index inbound_waiting on inbound (seq) where processed_at is null;
create table outbound (
  id bigserial primary key, tenant int references tenant on delete cascade,
  source text not null, n int not null,           -- the message being answered, and the order
  recipient text not null, body jsonb not null, about jsonb not null default '{}',
  state text not null default 'queued'
    check (state in ('queued','sending','accepted','delivered','read','failed','unknown')),
  attempts int not null default 0, next_try_at timestamptz not null default now(),
  urgent boolean not null default false,          -- a danger warning: never waits behind another message
  sent_at timestamptz,                             -- when the channel took it
  external_id text unique, error text, changed_at timestamptz not null default now(),
  unique (source, n));
create index outbound_waiting on outbound (id) where state = 'queued';
create index outbound_recipient on outbound (recipient, id desc);
create table draft (
  id serial primary key, tenant int not null references tenant on delete cascade,
  who text not null,                                           -- person:2 or vendor:1
  action text not null, data jsonb not null, asks jsonb,       -- asks: the open question; null: waiting for yes
  version int not null default 0,                              -- a new one each time the question changes
  key text not null,                                           -- the same start, handled again, makes no second draft
  summary text, state text not null default 'open' check (state in ('open','queued','saved','dropped')),
  created_at timestamptz not null default now());
create unique index draft_once on draft (tenant, who, key);
create unique index draft_one_open on draft (tenant, who) where state = 'open';
create table activity (
  id bigserial primary key, tenant int not null references tenant on delete cascade,
  person int, kind text not null, detail jsonb not null default '{}', at timestamptz not null default now());

create function own_rows(t text) returns void language plpgsql as $$ begin
  execute format('alter table %I enable row level security', t);
  execute format('create policy own on %I using (tenant = nullif(current_setting(''app.tenant'', true), '''')::int)
                  with check (tenant = nullif(current_setting(''app.tenant'', true), '''')::int)', t);
  execute format('grant select, insert, update on %I to saathi_app', t);
end $$;
select own_rows('draft'), own_rows('activity');
revoke update on activity from saathi_app;         -- add only
alter table tenant enable row level security;
create policy own on tenant using (id = nullif(current_setting('app.tenant', true), '')::int);
grant select, insert on tenant to saathi_app;
grant select, insert, update on inbound, outbound to saathi_app;   -- queues: the worker serves every tenant

-- The timer needs every tenant, and clearing old copies needs delete. Two narrow doors, nothing else.
create function tenants() returns table (id int, timezone text, visitor text, expired boolean)
  language sql security definer set search_path = public as
  $$ select id, timezone, visitor, coalesce(expires_at < now(), false) from tenant $$;
create function drop_visitor(p int) returns void language sql security definer set search_path = public as $$
  delete from inbound where sender like (select 'web:' || visitor || ':%' from tenant
    where id = p and visitor is not null and expires_at < now());
  delete from outbound where recipient like (select 'web:' || visitor || ':%' from tenant
    where id = p and visitor is not null and expires_at < now());
  delete from tenant where id = p and visitor is not null and expires_at < now() $$;
