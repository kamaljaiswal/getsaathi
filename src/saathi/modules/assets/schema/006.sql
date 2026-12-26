-- What kind of thing it is, in the place's own words, and who keeps it. Both may be unknown.
alter table asset add category text, add keeper int,
  add foreign key (keeper, tenant) references person (id, tenant);
