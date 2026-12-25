alter table contract add cost numeric(12,2) check (cost >= 0);      -- what was paid for this paper; empty: not said
