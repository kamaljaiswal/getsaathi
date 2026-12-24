"""Makes the tables: the kit's own, then each module's. A file runs once and is never edited after that."""
from pathlib import Path
from typing import Iterable

import psycopg
from psycopg import sql

from agentkit.module import Module, in_order

ROLE = "saathi_app"
LOCK = 7310                      # any number, as long as everyone uses the same


def apply(owner_url: str, app_password: str, modules: Iterable[Module]) -> None:
    """Safe to run again, and from two places at once."""
    _role(owner_url, app_password)
    parts = [("agentkit", Path(__file__).parent / "schema")]
    parts += [(m.name, Path(m.path) / "schema") for m in in_order(tuple(modules))]
    with psycopg.connect(owner_url, autocommit=True) as c:
        c.execute("select pg_advisory_lock(%s)", (LOCK,))      # let go when the connection closes
        c.execute(sql.SQL("grant usage on schema public to {}").format(sql.Identifier(ROLE)))
        c.execute("create table if not exists schema_file (part text, file text,"
                  " at timestamptz not null default now(), primary key (part, file))")
        done = set(c.execute("select part, file from schema_file").fetchall())
        for part, folder in parts:
            for file in sorted(folder.glob("*.sql")):
                if (part, file.name) in done:
                    continue
                with c.transaction():
                    c.execute(file.read_text())
                    c.execute("insert into schema_file (part, file) values (%s, %s)", (part, file.name))


def _role(owner_url: str, password: str) -> None:
    """The role belongs to the whole server but a lock to one database, so everyone takes it in the same one."""
    with psycopg.connect(owner_url, dbname="postgres") as c:
        c.execute("select pg_advisory_xact_lock(%s)", (LOCK,))
        there = c.execute("select 1 from pg_roles where rolname = %s", (ROLE,)).fetchone()
        c.execute(sql.SQL("{} role {} with login nosuperuser nobypassrls password {}").format(
            sql.SQL("alter" if there else "create"), sql.Identifier(ROLE), sql.Literal(password)))
