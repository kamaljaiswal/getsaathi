-- A silent vendor: when we reminded them, and when the managers heard that no day came. And whether it cannot wait.
-- What is with a vendor already counts as dealt with: the first round after an update writes to nobody about it.
alter table complaint add nudged_at timestamptz default now(), add silent_at timestamptz default now(), add urgent boolean not null default false;
alter table complaint alter nudged_at drop default, alter silent_at drop default;
