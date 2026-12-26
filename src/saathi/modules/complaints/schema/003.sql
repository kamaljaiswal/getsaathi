-- What the vendor asks for this repair, and whether a manager agreed: empty while nobody has answered.
alter table complaint add quote numeric(12,2) check (quote > 0), add quote_ok boolean;
