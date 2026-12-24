from pathlib import Path

from agentkit.storage import db
from saathi.app import sample
from saathi.app.settings import settings
from saathi.modules import vendors


def test_one_address_may_serve_two_places(gym, run):
    import psycopg
    other = sample.load(settings().owner_url, Path(__file__).parents[3] / "sample" / "gym.yaml", prefix="other")
    with psycopg.connect(settings().owner_url) as c:
        c.execute("update vendor set address = 'console:fitworld' where address = 'other:fitworld'")

    async def work():
        found = await vendors.at("console:fitworld")
        assert [v.tenant for v in found] == [gym, other] and {v.role for v in found} == {"vendor"}
        assert await vendors.at("console:ravi") == []
        async with db.tx(gym) as c:
            fitworld = await vendors.get(c, found[0].id)
            assert (fitworld.name, fitworld.messages_ok, fitworld.calls_ok) == ("FitWorld", True, True)
            coolcare = await vendors.get(c, (await vendors.at("console:coolcare"))[0].id)
            assert coolcare.messages_ok and not coolcare.calls_ok
    run(work())
