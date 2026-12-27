""""Which one?" answered in another script: the report must go on, not ask again for ever."""
import test_web
from test_web import heard, ready, site, visitor, work_off  # noqa: F401

from saathi.app import names

BENGALI = "থ্রেডমিল এক উইন্ডোর কাছে।"


def test_an_answer_in_other_letters_is_understood(site, run, monkeypatch):  # noqa: F811
    async def english(text, language):
        return {BENGALI: "Treadmill one near the window."}[text]
    monkeypatch.setattr(names, "into_english", english)
    monkeypatch.setattr(test_web, "CHAT", [(r"treadmill is not", ("complaints_report", {"machine": "treadmill", "problem": "not starting"}))])

    async def work():
        await ready()
        async with visitor() as v:
            await v.post("/demo/start", json={"place": "gym"})
            for said in ("treadmill is not starting", BENGALI):
                await v.post("/demo/send", json={"who": "ravi", "text": said})
                await work_off()
            last = (await heard(v, "ravi"))[-1]
            assert "Treadmill 1" in last and "Shall I note this fault" in last
            await v.post("/demo/send", json={"who": "ravi", "text": "yes"})
            await work_off()
            assert not (await heard(v, "ravi"))[-1].startswith("Which one")
    run(work())
