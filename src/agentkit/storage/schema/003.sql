-- Sign-in. Asked before the tenant is known, like the queues. No code, cookie or number is kept here, only their hashes.
create table login_code (
  id bigserial primary key, asker text not null, tenant int references tenant on delete cascade, person int,   -- both empty: nobody has this address
  hash text not null, tries int not null default 0, created_at timestamptz not null default now(), ended_at timestamptz);
create index login_code_asker on login_code (asker, id desc);
create table web_session (
  hash text primary key, tenant int not null references tenant on delete cascade, person int not null,
  created_at timestamptz not null default now(), expires_at timestamptz not null, ended_at timestamptz);
create index web_session_person on web_session (tenant, person);
grant select, insert, update, delete on login_code, web_session to saathi_app;
grant usage on sequence login_code_id_seq to saathi_app;
