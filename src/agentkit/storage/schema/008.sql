-- What an admin switches for their own place. No row: everything is off.
create table place_setting (
  tenant int primary key references tenant on delete cascade,
  voice_replies boolean not null default false);   -- a reply to a voice note can also be heard
select own_rows('place_setting');
