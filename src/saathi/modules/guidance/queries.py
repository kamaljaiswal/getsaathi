"""Answers, documents and their passages."""
import re
from dataclasses import dataclass

from agentkit.storage import db

FOUND = 3                        # passages given to a model: enough to answer from, little enough to read


@dataclass(frozen=True)
class Answered:
    id: int
    question: str
    answer: str


async def answers(c) -> list[Answered]:
    return [Answered(**r) for r in await db.rows(c, "select id, question, answer from faq order by id")]


async def like(c, words: str) -> list[Answered]:
    """The answers whose question shares a word that tells something. "The" or "what" is not one."""
    wanted = _any_of(words)
    if not wanted:
        return []
    found = await db.rows(c, "select f.id, f.question, f.answer from faq f, to_tsquery('english', %s) q"
                             " where to_tsvector('english', f.question) @@ q"
                             " order by ts_rank(to_tsvector('english', f.question), q) desc, f.id limit %s", wanted, FOUND)
    return [Answered(**r) for r in found]


async def add_answer(c, tenant: int, question: str, answer: str) -> None:
    await c.execute("insert into faq (tenant, question, answer) values (%s, %s, %s)", (tenant, question, answer))


async def remove_answer(c, id: int) -> bool:
    return bool(await db.one(c, "delete from faq where id = %s returning id", id))


async def documents(c) -> list[dict]:
    return await db.rows(c, "select d.id, d.title, d.created_at, count(p.id) as passages from document d"
                            " left join passage p on p.document = d.id group by d.id order by d.id")


async def add_document(c, tenant: int, title: str, parts: list[str]) -> None:
    id = (await db.one(c, "insert into document (tenant, title) values (%s, %s) returning id", tenant, title))["id"]
    for part in parts:
        await c.execute("insert into passage (tenant, document, body) values (%s, %s, %s)", (tenant, id, part))


async def remove_document(c, id: int) -> bool:
    return bool(await db.one(c, "delete from document where id = %s returning id", id))


def _any_of(words: str) -> str:
    """For a text search in which any one of the words may match."""
    return " | ".join(re.findall(r"[^\W_]{2,}", words.lower())[:20])


async def search(c, words: str) -> list[dict]:
    """The passages that share most with these words. Any word may match: a question is never worded as the paper is."""
    wanted = _any_of(words)
    if not wanted:
        return []
    return await db.rows(c, "select d.title, p.body from passage p join document d on d.id = p.document, to_tsquery('english', %s) q"
                            " where p.words @@ q order by ts_rank(p.words, q) desc, p.id limit %s", wanted, FOUND)
