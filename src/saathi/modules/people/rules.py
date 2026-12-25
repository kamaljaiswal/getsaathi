"""Who may change whom. The number is the sign-in, so whoever may change it can take over the account."""
from dataclasses import dataclass
from datetime import datetime, timedelta

OWNERS = 2
REST = timedelta(hours=24)       # after a new number: nothing about people may be changed from it


@dataclass(frozen=True)
class Member:
    id: int
    name: str
    role: str                    # staff | manager, as everywhere
    owner: bool
    active: bool
    address: str | None
    number_changed_at: datetime | None = None

    @property
    def rank(self) -> str:
        """What people call it: owner, admin or staff."""
        return "owner" if self.owner else "admin" if self.role == "manager" else "staff"


def resting(me: Member, now: datetime) -> bool:
    return bool(me.number_changed_at and now - me.number_changed_at < REST)


def may_add(me: Member, rank: str) -> bool:
    """An owner is never added: they are asked, and accept themselves."""
    return rank == "staff" and me.role == "manager" or rank == "admin" and me.owner


def may_remove(me: Member, other: Member) -> bool:
    return me.id != other.id and not other.owner and may_add(me, other.rank)


def may_change_number(me: Member, other: Member) -> bool:
    if me.id == other.id:
        return False                                     # a stolen, signed-in phone must not take the account along
    return me.owner if other.owner else may_add(me, other.rank)


def may_change_rank(me: Member, other: Member, rank: str) -> bool:
    return me.owner and not other.owner and me.id != other.id and rank in ("admin", "staff") and rank != other.rank


def may_ask_to_own(me: Member, other: Member, owners: int) -> bool:
    return me.owner and other.rank == "admin" and owners < OWNERS
