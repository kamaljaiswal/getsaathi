create index inbound_sender on inbound (sender, created_at);
-- A web visitor is known by a secret in their cookie. This finds their own copy, and nobody else's.
create function visitor_tenant(p text) returns int language sql security definer set search_path = public as
  $$ select id from tenant where visitor = p and expires_at > now() $$;
