"""Who is in the place, for the admin's People page, and changing what is kept about them.

A number is how somebody signs in and is written to. So it must be on the approved list, a made-up place has none,
and the rules of people/rules.py say who may give whom a new one."""
from datetime import datetime, timezone

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from agentkit import signin as kit
from agentkit.channels.whatsapp import NAME
from agentkit.storage import db
from saathi.app import tongues
from saathi.app.home import question
from saathi.app.settings import settings
from saathi.app.signin import here, ours
from saathi.modules import people, vendors
from saathi.modules.people import rules

router = APIRouter()
NOT_HERE = "This one is not here."


class Person(BaseModel):
    name: str = Field(max_length=80)
    language: str = Field(max_length=5)
    rank: str = Field(max_length=10)
    number: str | None = Field(None, max_length=30)      # None: as it is. Empty: not connected


class Firm(BaseModel):
    name: str = Field(max_length=80)
    language: str = Field(max_length=5)
    number: str | None = Field(None, max_length=30)
    messages: bool
    calls: bool


def manager(signed=Depends(here)):
    if signed[0].role != "manager":
        raise HTTPException(403, "Only an admin can see the people.")
    return signed


def _reached(address: str | None) -> str:
    """Where we write to them. Never the whole number."""
    kind, _, rest = (address or "").partition(":")
    return f"WhatsApp, ending {rest[-4:]}" if kind == NAME else "Practice chat" if kind == "web" else "Not connected"


def _may_edit(me: rules.Member, other: rules.Member) -> bool:
    return me.id == other.id or (me.owner if other.owner else rules.may_add(me, other.rank))


async def _made_up(c, tenant: int) -> bool:
    return (await db.one(c, "select visitor is not null as v from tenant where id = %s", tenant))["v"]


@router.get("/api/team")
async def team(response: Response, signed=Depends(manager)) -> dict:
    who, me = signed
    response.headers["Cache-Control"] = "no-store"
    async with db.tx(who.tenant) as c:
        everyone = [(p, await people.member(c, p.id)) for p in await people.everyone(c)]
        return {"people": [{"id": p.id, "name": p.name, "rank": m.rank, "reached": _reached(p.address), "language": p.language,
                            "may": {"edit": _may_edit(me, m), "rank": rules.may_change_rank(me, m, "staff" if m.rank == "admin" else "admin"),
                                    "number": rules.may_change_number(me, m)}} for p, m in everyone],
                "vendors": [{"id": v.id, "name": v.name, "reached": _reached(v.address), "messages": v.messages_ok, "calls": v.calls_ok,
                             "language": v.language} for v in await vendors.everyone(c)],
                "languages": [{"code": code, "name": name} for code, name in tongues.NAMES.items()],
                "numbers": not await _made_up(c, who.tenant),
                "question": await question(c, who)}


def _name(typed: str) -> str:
    name = " ".join(typed.split())
    if not 2 <= len(name) <= 40 or any(ch in name for ch in '"<>{}[]'):      # names go into messages
        raise HTTPException(422, "Please give a name of 2 to 40 letters, without quotes or brackets.")
    return name


def _language(code: str) -> str:
    if code not in tongues.NAMES:
        raise HTTPException(422, "Please choose a language from the list.")
    return code


async def _address(c, tenant: int, typed: str) -> str | None:
    if not typed.strip():
        return None
    if await _made_up(c, tenant):
        raise HTTPException(403, "This is a made-up place. No number can be given here.")
    number = "".join(ch for ch in typed if ch.isascii() and ch.isdigit())
    if number not in settings().whatsapp_allowed:
        raise HTTPException(422, "This number is not on the approved list. Type it with the country code, or ask for it to be added to the list.")
    return f"{NAME}:{number}"


@router.post("/api/team/people/{id}", dependencies=[Depends(ours)])
async def change_person(id: int, given: Person, signed=Depends(manager)) -> dict:
    who, me = signed
    name, language = _name(given.name), _language(given.language)
    if rules.resting(me, datetime.now(timezone.utc)):
        raise HTTPException(403, "Your number is new. For one day nothing about people can be changed from it.")
    try:
        async with db.tx(who.tenant) as c:
            other = await people.member(c, id)
            if not other or not other.active:
                raise HTTPException(404, NOT_HERE)
            if not _may_edit(me, other):
                raise HTTPException(403, "Only an owner can change an admin.")
            role, address = "manager" if other.rank != "staff" else "staff", other.address
            if given.rank != other.rank:
                if not rules.may_change_rank(me, other, given.rank):
                    raise HTTPException(403, "You cannot change this role.")
                role = "manager" if given.rank == "admin" else "staff"
            if given.number is not None:
                if not rules.may_change_number(me, other):
                    raise HTTPException(403, "You cannot change this number.")
                address = await _address(c, who.tenant, given.number)
                if address and any(v.address == address for v in await vendors.everyone(c)):
                    raise HTTPException(409, "That number is already a vendor's.")
            await people.change(c, id, name, role, language, address)
            if role != ("manager" if other.rank != "staff" else "staff") or address != other.address:
                await kit.sign_out_all(c, who.tenant, id)
            await db.log(c, who, "people", person=id, number=address != other.address, rank=given.rank != other.rank)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "That number is already in use.") from None
    return {"told": ["Saved."]}


@router.post("/api/team/vendors/{id}", dependencies=[Depends(ours)])
async def change_vendor(id: int, given: Firm, signed=Depends(manager)) -> dict:
    who = signed[0]
    name, language = _name(given.name), _language(given.language)
    if rules.resting(signed[1], datetime.now(timezone.utc)):
        raise HTTPException(403, "Your number is new. For one day nothing about people can be changed from it.")
    used = None
    try:
        async with db.tx(who.tenant) as c:
            try:
                was = await vendors.get(c, id)
            except LookupError:
                raise HTTPException(404, NOT_HERE) from None
            address = was.address if given.number is None else await _address(c, who.tenant, given.number)
            if address != was.address and address:
                used = address
                if any(v.address == address for v in await vendors.everyone(c)):
                    raise HTTPException(409, "That number is already another vendor's.")
            if (given.messages or given.calls) and not address:
                raise HTTPException(422, "Give their number before marking that they agreed.")
            if used and await people.at(used):
                raise HTTPException(409, "That number is already one of your people's.")
            await vendors.change(c, id, name, language, address, given.messages, given.calls)
            await db.log(c, who, "people", vendor_changed=id, number=address != was.address, messages=given.messages, calls=given.calls)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "There is already a vendor with that name.") from None
    return {"told": ["Saved."]}
