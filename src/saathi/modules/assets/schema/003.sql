-- What it cost to buy, and the bill. All of it may be unknown.
alter table asset add bought date, add price numeric(12,2) check (price >= 0), add seller text, add invoice text, add invoice_file int;
