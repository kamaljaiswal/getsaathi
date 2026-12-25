-- The staff message that asked for it: two managers may both be asked, and it is saved once.
alter table contract add source text;
create unique index contract_source on contract (tenant, source);
