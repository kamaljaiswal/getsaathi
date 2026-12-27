"""Numbers as people say them: "3", "third", "mooru", "teesra", in Latin letters or their own."""
import re
import unicodedata

CARDINAL = """
1 one ek ondu एक ಒಂದು
2 two do eradu yeradu दो ಎರಡು
3 three teen tin mooru muru तीन ಮೂರು
4 four char chaar nalku naalku चार ನಾಲ್ಕು
5 five panch paanch aidu aydu पांच पाँच ಐದು
6 six che chhe chhah aaru छह छः छे ಆರು
7 seven saat elu yelu सात ಏಳು
8 eight aath entu आठ ಎಂಟು
9 nine nau ombattu नौ ಒಂಬತ್ತು
10 ten das hattu दस ಹತ್ತು
"""
ORDINAL = """
1 first 1st pehla pehli pehle pahla pahli pahle modala modalane modalaneya modalaneyadu ondane ondaneya पहला पहली पहले ಮೊದಲ ಮೊದಲನೇ ಮೊದಲನೆಯ ಮೊದಲನೆಯದು
2 second 2nd doosra doosri doosre dusra dusri dusre eradane eradaneya eradaneyadu yeradane yeradaneya दूसरा दूसरी दूसरे ಎರಡನೇ ಎರಡನೆಯ ಎರಡನೆಯದು
3 third 3rd teesra teesri teesre tisra tisri tisre moorane mooraneya mooraneyadu murane muraneya तीसरा तीसरी तीसरे ಮೂರನೇ ಮೂರನೆಯ ಮೂರನೆಯದು
4 fourth 4th chautha chauthi chauthe nalkane nalkaneya nalkaneyadu naalkane naalkaneya चौथा चौथी चौथे ನಾಲ್ಕನೇ ನಾಲ್ಕನೆಯ ನಾಲ್ಕನೆಯದು
5 fifth 5th panchva panchwa paanchva paanchwa panchvi paanchvi aidane aidaneya aidaneyadu पांचवा पाँचवा पांचवां पाँचवाँ पांचवीं ಐದನೇ ಐದನೆಯ ಐದನೆಯದು
6 sixth 6th chhatha chhathi chatha aarane aaraneya छठा छठी ಆರನೇ ಆರನೆಯ
7 seventh 7th saatva saatwa saatvi elane elaneya yelane सातवां सातवा सातवीं ಏಳನೇ ಏಳನೆಯ
8 eighth 8th aathva aathwa aathvi entane entaneya आठवां आठवा आठवीं ಎಂಟನೇ ಎಂಟನೆಯ
9 ninth 9th nauva nauvi ombattane नौवां नौवीं ಒಂಬತ್ತನೇ ಒಂಬತ್ತನೆಯ
10 tenth 10th dasva daswa dasvi hattane दसवां दसवीं ಹತ್ತನೇ ಹತ್ತನೆಯ
"""
LAST = set("last aakhri akhri aakhiri koneya koneyadu आखिरी आख़िरी ಕೊನೆಯ ಕೊನೆಯದು".split())
# "2 days ago", "at 5 pm": a number of something else.
_OF_SOMETHING = set("""day days time times week weeks month months year years hour hours hr hrs minute minutes min mins pm am oclock
rs rupees people din dino baar hafte mahine saal ghante baje dina dinada sala vaara tingalu gante varsha दिन बार घंटे बजे ದಿನ ಸಲ ಗಂಟೆ""".split())


def _table(text: str) -> dict[str, int]:
    return {word: int(n) for n, *words in (line.split() for line in text.strip().splitlines()) for word in words}


_CARDINAL, _ORDINAL = _table(CARDINAL), _table(ORDINAL)


def digit(word: str) -> int | None:
    """"3", or "03", or a 3 in another script."""
    return int(word) if word.isdecimal() and len(word) < 5 else None


def digits(text: str) -> str:
    """"फैन तीन" becomes "फैन 3": a translator may make it "Fan III"."""
    return " ".join(str(_CARDINAL[w]) if w in _CARDINAL and not w.isascii() else w for w in text.split())


_HINDI_VERBS = set("hai hain he ho pada padi pade tha thi hi raha rahi gaya gayi".split())


def loosen(words: list[str]) -> list[str]:
    """"t3" becomes "t", "3", so that "T3", "T-3" and "t 3" are the same. "3rd" stays.
    The Hindi "band hai", it is off, is left out: it names no band."""
    out = []
    for i, w in enumerate(words):
        if w == "band" and i + 1 < len(words) and words[i + 1] in _HINDI_VERBS:
            continue
        out += [w] if w in _ORDINAL else re.findall(r"\d+|\D+", w)
    return [str(int(w)) if digit(w) is not None else unicodedata.normalize("NFC", w) for w in out]


def said(words: list[str]) -> list[tuple[int, int, bool]]:
    """(where, which number, is it an order like "third") for each number that can point at a thing."""
    out = []
    for i, w in enumerate(words):
        after = words[i + 1] if i + 1 < len(words) else ""
        before = words[i - 1] if i else ""
        if w in _ORDINAL:
            out.append((i, _ORDINAL[w], True))
        elif (n := digit(w) if digit(w) is not None else _CARDINAL.get(w)) is not None:
            pronoun = w == "one" and before in ("the", "this", "that", "which", "any", "other")
            if after not in _OF_SOMETHING and not pronoun and not (w == "do" and after in ("not", "you", "we", "i")):
                out.append((i, n, False))
    if len(out) > 1:                 # "the second one"
        out = [x for x in out if words[x[0]] != "one"] or out[:1]
    return out


AND = set("and aur mattu और ಮತ್ತು".split())
EITHER = set("or ya athava या ಅಥವಾ".split())             # "1 or 3, I am not sure"


def rows(words: list[str]) -> list[tuple[str, set[int]]]:
    """Numbers named together, as in "fan 1, 2 and 3", with the word before them. Nothing if they are not sure themselves."""
    out, i = [], 1
    while i < len(words) and not EITHER & set(words):
        j = i
        while j < len(words) and (digit(words[j]) is not None or words[j] in AND and j > i):
            j += 1
        numbers = {digit(w) for w in words[i:j]} - {None}
        if len(numbers) > 1 and AND & set(words[i:j]):
            out.append((words[i - 1], numbers))
        i = max(j, i + 1)
    return out
