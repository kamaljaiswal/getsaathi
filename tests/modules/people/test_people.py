from agentkit.storage import db
from saathi.modules import people


def test_people(gym, run):
    async def work():
        ravi = await people.at("console:ravi")
        assert (ravi.name, ravi.role, ravi.language, ravi.tenant, ravi.who) == ("Ravi", "staff", "kn", gym, f"person:{ravi.id}")
        assert await people.at("console:nobody") is None and await people.at("console:fitworld") is None
        async with db.tx(gym) as c:
            assert await people.get(c, ravi.id) == ravi
            assert [m.name for m in await people.managers(c)] == ["Suresh"]
            await people.remember_language(c, ravi.id, "hi")
        assert (await people.at("console:ravi")).language == "hi"
        async with db.tx(gym) as c:
            await c.execute("update person set active = false where id = %s", (ravi.id,))
        assert await people.at("console:ravi") is None
    run(work())
