"""What the router is asked about a message, besides which agent it is for."""
from agentkit.sarvam.router import best

SPECIAL = 0.7                   # else the usual warning
CLEARLY = 0.3                   # by this much a correction must lead over "one more", for the open report is then dropped
ANSWERS = {                      # a draft is waiting: what is this message about?
    "correction": "Says the report above is wrong: not that machine or not that problem, but a different one instead. "
                  "For example: no, the other one; not this, that; nahi, woh wala; beda, adu alla.",
    "another": "The report above is right, and one more machine has a problem too: also, too, bhi, kooda. "
               "Or a new problem is told without saying that the report is wrong.",
    "other": "A question, a yes, thanks, or anything else."}
DETAILS = {"details": "Tells more about the same thing, or answers the question above: its name, its place, a company, a date, how long, a part."}
DANGER = {
    "danger": "Fire, smoke, burning smell, sparks, electric shock or current in the body of a machine, gas leak, explosion, "
              "somebody hurt, fallen or stuck in a machine.",
    "none": "Anything else: a machine that is broken, noisy, leaking water, not starting or not cooling, a loose or torn part, "
            "a question such as where the first aid box or the fire extinguisher is, an answer, a greeting, what a repair cost, or what was wrong with something that is repaired now."}
ADVICE = {                       # asked beside DANGER, never instead of it
    "usual": "A machine burns, smokes, sparks, leaks or gives shocks, or caught somebody's hand, hair or clothes. Or it is no danger at all.",
    "trapped": "People are shut in and cannot get out: stuck inside a lift, a room or a cabin.",
    "life": "A sick patient is connected to this machine right now, for breathing, oxygen or the heart, and it fails or sounds an alarm."}

NONE = ("None of these. It asks for something else, even about the same thing: how a repair or a thing stands now, who repairs it, what it cost, "
        "its warranty, or a vendor's number. Or it asks nothing: it only tells something, such as where a thing is kept, a name, a date or that something is done.")


def peril_of(likely: dict[str, dict[str, float]], enough: float) -> str | None:
    """Which danger, or None. The first question alone says if there is one; the second only chooses the advice, and only if it is sure."""
    if likely.get("danger", {}).get("danger", 0) < enough:
        return None
    label, score = best(likely.get("advice", {}))
    return label if label in ("trapped", "life") and score >= SPECIAL else "danger"


def named(said: str, on_record: set[str]) -> set[str]:
    return {n.lower() for n in on_record if n and n.lower() in said.lower()}


def fits(ready: list, about: set[str]) -> list:
    """The written answers that this message may ask for. `about`: what it names. "Is the CCTV camera working?" names a thing that "How long is CCTV recording kept?" does not."""
    return [a for a in ready if all(n in a.question.lower() for n in about)]


def about_draft(likely: dict[str, float]) -> str:
    """What a message is about while a draft waits. In doubt it is one more: nothing that was told may be lost."""
    label = best(likely)[0]
    return "another" if label == "correction" and likely[label] - likely.get("another", 0) < CLEARLY else label
