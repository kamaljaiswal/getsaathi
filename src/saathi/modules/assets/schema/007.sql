-- A thing that has left: sold, scrapped, given away or lost. Its record and history stay.
alter table asset add retired_on date, add retired_how text check (retired_how in ('sold', 'scrapped', 'given', 'lost')),
  add retired_for numeric(12,2) check (retired_for >= 0), add retired_by int,
  add foreign key (retired_by, tenant) references person (id, tenant),
  add check ((retired_on is null) = (retired_how is null));
