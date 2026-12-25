-- Do they write Hindi or Kannada in its own letters, or in English ones? We answer the same way.
alter table person add own_letters boolean not null default true;
