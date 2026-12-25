-- The staff message that asked for it: two managers may both be asked, and it is added once.
alter table asset add source text;
create unique index asset_source on asset (tenant, source);
