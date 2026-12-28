"""What people say about a fault, and what we say back. Plain words."""
import re

from agentkit.drafts import asking, split

# Words that say only that something is wrong, and the small words around them.
VAGUE = set("""problem problems issue issues fault faulty trouble complaint complain repair repairs service fix broken bad wrong damaged
something some urgent urgently asap jaldi turant arjent ok okay good proper properly right fine not no
kharab kharaab gadbad dikkat samasya samasye pareshani tondare haalagide halagide haalaagide halagi hogide hogi hogide kettide ketthogide
kettu theek thik sahi sari nahi nahin illa
खराब ख़राब गड़बड़ दिक्कत समस्या परेशानी ठीक नहीं ಹಾಳಾಗಿದೆ ಕೆಟ್ಟಿದೆ ಕೆಟ್ಟುಹೋಗಿದೆ ಸಮಸ್ಯೆ ತೊಂದರೆ ಖರಾಬ್ ಸರಿ ಇಲ್ಲ""".split())
SMALL = set("""the a an is are was has have had having got it its this that there with in on of to my our i we please very machine needs need
report hi hello sir madam bhai still again also now does do did
hai hain ho gaya gayi gaye raha rahi mein ka ki ke ko se bahut bohot ek yeh ye woh
ide idhe agide aagide agidhe aagidhe thumba tumba ondu idu adu nalli
है हैं हो गया गई में का की के को बहुत यह ये ಇದೆ ಆಗಿದೆ ತುಂಬಾ ಇದು ಅದು""".split())
ALIKE = {w: first for first, others in {            # the model writes problems in simple English
    "dead": "dead start starts starting stopped work works working power",
    "noise": "noise noises noisy loud sound sounds", "leak": "leak leaks leaking drip drips dripping",
    "cool": "cool cooling cold"}.items() for w in others.split()}
NOT_ON = re.compile(r"\bon (nahi|nahin|nai|aag\w*|hog\w*)\b|\bnot on\b|ऑन नहीं|ಆನ್ ಆಗ", re.IGNORECASE)   # small words that together do say it
NOT_KNOWN = re.compile(r"\b(do\s?n.?t|do not|not) (know|sure)\b|\bno idea\b|\b(pata|maloom) nahi|\bnahi pata\b|\bgott?h?illa\b|पता नहीं|ಗೊತ್ತಿಲ್ಲ", re.IGNORECASE)
STILL = re.compile(r"\b(still|yet|abhi\s+(bhi|tak)|ab\s+(bhi|tak)|innu|innoo)\b|अभी\s+(भी|तक)|अब\s+(भी|तक)|ಇನ್ನೂ", re.IGNORECASE)
URGENT = re.compile(r"(?<!not )(?<!no )(?<!isnt )(?<!isn't )\burgent(ly)?\b|\basap\b|\bright away\b|\b(turant|turtu|arjent)\b|\bjaldi\s+(se\s+)?(bhej|kar|theek|thik|aa|bula|chahiye)\w*"
                    r"|\bemergency\b(?!\s+(light|lamp|exit|stop|door|button|switch|brake|kit|number))|अर्जेंट|अर्जेन्ट|तुरंत|जल्दी\s+(भेज|कर|ठीक|आ|बुला)|ತುರ್ತು|ಅರ್ಜೆಂಟ್", re.IGNORECASE)
MARK = re.compile(r"\b(mark|make|set|treat|note)\b.*\burgent\b|\burgent\s+(kar|maad|mad)\w*|\b(it|this|that)( i|')s\s+(very\s+)?urgent\b", re.IGNORECASE)      # about one that is reported
NOT_ANSWERS = set("yes no ok okay haan ha ji haudu beda nahi sari thanks thank you hello hi namaste namaskara हाँ नहीं ಹೌದು ಬೇಡ".split())


MOVES = {
    "open": {"told", "fixed", "closed", "cancelled"},
    "told": {"told", "visit", "refused", "fixed", "closed", "cancelled"},
    "visit": {"visit", "told", "refused", "fixed", "closed", "cancelled"},      # a new day, or told again
    "refused": {"told", "fixed", "closed", "cancelled"},
    "fixed": {"closed", "open", "told"},                                         # or it is still broken
    "closed": set(), "cancelled": set()}


def urgent(said: str) -> bool:
    return bool(URGENT.search(said))


def may_move(now: str, to: str) -> bool:
    return to in MOVES[now]


def vague(problem: str, machine: str = "") -> bool:
    """Empty, or only "it is bad". `machine`: its names, which say nothing about the fault."""
    if NOT_ON.search(problem):
        return False
    names = set(split(machine))
    return not [w for w in split(problem) if w not in VAGUE | SMALL | names and not w.isdecimal()]


def problem_from(problem: str, said: str, machine: str) -> str | None:
    """The problem as told, or None: not said, or the person's own words were vague and a model filled it in."""
    if vague(problem, machine) or (said.strip() and vague(said, machine)):
        return None
    return tidy(problem)


def tidy(text: str) -> str:
    return " ".join(text.split()).strip(" .!,;:")[:200]


def _meaning(problem: str) -> set[str]:
    return {ALIKE.get(w, w) for w in split(problem) if w not in VAGUE | SMALL}


def same(a: str, b: str) -> bool:
    """Do these speak of the same fault? Unsure means no: the person then sees both, and nothing is lost."""
    x, y = _meaning(a), _meaning(b)
    return x == y or bool(x and y) and (x <= y or y <= x)


def together(before: str, now: str) -> str:
    return before if _meaning(now) <= _meaning(before) else f"{before}; {now}"[:400]


def is_answer(text: str) -> bool:
    """Can this say what is wrong? Not a question of theirs, and not only "yes" or "hello"."""
    return bool(set(split(text)) - NOT_ANSWERS) and not asking(text) and not NOT_KNOWN.search(text)


def names(people: list[str]) -> str:
    return people[0] if len(people) == 1 else f"{', '.join(people[:-1])} and {people[-1]}"


def hello(vendor: str, place: str) -> str:
    return f"Hello {vendor}. This is from {place}."


def to_vendor(vendor: str, place: str, machine: str, problem: str, again: bool = False, urgent: bool = False, contact: str = "") -> str:
    needs = "still needs a repair" if again else "needs a repair"
    return f"{hello(vendor, place)} {machine} {needs}: {problem}.{' It is urgent.' if urgent else ''}{f' Ask for {contact} when you come.' if contact else ''} Which day can you come?"
