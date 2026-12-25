"""Signing in on the web with a code sent to the address a person already chats from. No passwords.

The caller sends the code; neither it nor the address is stored, only hashes. An address nobody has gets the same answers as any other.
"""
import hashlib
import hmac
import secrets

from agentkit.storage import db

CODE_MINUTES, TRIES, REST_SECONDS, CODES_AN_HOUR, SESSION_DAYS = 5, 5, 30, 5, 30


class Wait(Exception):
    """Too soon or too often."""


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _keyed(key: str, address: str, code: str = "") -> str:
    """With only a million codes, or numbers, a plain hash could be undone by trying them all."""
    return hmac.new(key.encode(), f"{address}:{code}".encode(), hashlib.sha256).hexdigest()


async def _lock(c, asker: str) -> None:
    await c.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"signin:{asker}",))


async def new_code(key: str, address: str, tenant: int | None, person: int | None) -> str:
    """The code to send. Any earlier one stops working."""
    code, asker = f"{secrets.randbelow(1_000_000):06d}", _keyed(key, address)
    async with db.tx() as c:
        await _lock(c, asker)
        last = await db.one(c, "select count(*) as n, coalesce(max(created_at) > now() - make_interval(secs => %s), false) as soon from login_code"
                               " where asker = %s and created_at > now() - interval '1 hour'", REST_SECONDS, asker)
        if last["soon"]:
            raise Wait("Please wait half a minute before asking for a new code.")
        if last["n"] >= CODES_AN_HOUR:
            raise Wait("That is enough codes for now. Please try again in an hour.")
        await c.execute("update login_code set ended_at = now() where asker = %s and ended_at is null", (asker,))
        await c.execute("insert into login_code (asker, tenant, person, hash) values (%s, %s, %s, %s)",
                        (asker, tenant, person, _keyed(key, address, code)))
    return code


async def check_code(key: str, address: str, code: str) -> tuple[int, int] | None:
    """Tenant and person, once. None: wrong, too old, used, or tried too often. We do not say which."""
    asker = _keyed(key, address)
    async with db.tx() as c:
        await _lock(c, asker)
        row = await db.one(c, "select * from login_code where asker = %s and ended_at is null and tries < %s"
                              " and created_at > now() - make_interval(mins => %s) order by id desc limit 1", asker, TRIES, CODE_MINUTES)
        if not row:
            return None
        good = hmac.compare_digest(row["hash"], _keyed(key, address, code)) and row["person"] is not None
        await c.execute("update login_code set tries = tries + 1, ended_at = case when %s then now() end where id = %s", (good, row["id"]))
        return (row["tenant"], row["person"]) if good else None


async def open_session(tenant: int, person: int) -> str:
    """The secret for the cookie."""
    token = secrets.token_urlsafe(32)
    async with db.tx() as c:
        await c.execute("insert into web_session (hash, tenant, person, expires_at) values (%s, %s, %s, now() + make_interval(days => %s))",
                        (_hash(token), tenant, person, SESSION_DAYS))
    return token


async def whose(token: str) -> tuple[int, int] | None:
    if not token:
        return None
    async with db.tx() as c:
        row = await db.one(c, "select tenant, person from web_session where hash = %s and ended_at is null and expires_at > now()", _hash(token))
    return (row["tenant"], row["person"]) if row else None


async def sign_out(token: str) -> None:
    async with db.tx() as c:
        await c.execute("update web_session set ended_at = now() where hash = %s and ended_at is null", (_hash(token),))


async def sign_out_all(c, tenant: int, person: int) -> None:
    """On every device: they left, their role or their number changed, or they asked. In the caller's transaction."""
    await c.execute("update web_session set ended_at = now() where tenant = %s and person = %s and ended_at is null", (tenant, person))
    await c.execute("update login_code set ended_at = now() where tenant = %s and person = %s and ended_at is null", (tenant, person))


async def clean() -> None:
    async with db.tx() as c:
        await c.execute("delete from login_code where created_at < now() - interval '1 day'")
        await c.execute("delete from web_session where coalesce(ended_at, expires_at) < now() - interval '30 days'")
