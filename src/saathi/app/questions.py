"""What the router is asked about a message, besides which agent it is for."""
from agentkit.sarvam.router import best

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
            "a question, an answer or a greeting."}


def about_draft(likely: dict[str, float]) -> str:
    """What a message is about while a draft waits. In doubt it is one more: nothing that was told may be lost."""
    label = best(likely)[0]
    return "another" if label == "correction" and likely[label] - likely.get("another", 0) < CLEARLY else label
