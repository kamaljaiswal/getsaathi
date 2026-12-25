-- The admin's own words. An answer is sent as written; a document is cut into passages that can be searched.
create table faq (
  id serial primary key, tenant int not null references tenant on delete cascade,
  question text not null, answer text not null);
create table document (
  id serial primary key, tenant int not null references tenant on delete cascade,
  title text not null, created_at timestamptz not null default now(), unique (id, tenant));
create table passage (
  id serial primary key, tenant int not null, document int not null, body text not null,
  words tsvector generated always as (to_tsvector('english', body)) stored,
  foreign key (document, tenant) references document (id, tenant) on delete cascade);
create index passage_words on passage using gin (words);
select own_rows('faq'), own_rows('document'), own_rows('passage');
grant delete on faq, document, passage to saathi_app;
