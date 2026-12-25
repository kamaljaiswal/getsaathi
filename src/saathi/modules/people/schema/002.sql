-- An owner is a manager who may also change managers, owners and rules. One or two in each place.
alter table person add owner boolean not null default false, add number_changed_at timestamptz,
  add check (not owner or role = 'manager');
update person set owner = true where id in (select min(id) from person where role = 'manager' and active group by tenant);
