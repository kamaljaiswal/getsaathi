-- Asked once at each step before the end, whatever the number of managers.
alter table renewal add step int not null,       -- days before the end; 0: a manager wanted it
  add day date not null,                         -- of the question or the answer, where the place is
  add reached boolean not null default true;     -- false: our question did not arrive
create unique index renewal_once on renewal (contract, step);
