"""What short words mean, in English, Hindi and Kannada, in their own letters or English ones. No AI: these must never go wrong."""
import re
import unicodedata

from saathi.app import peril, tongues

THUMBS_UP, THUMBS_DOWN = {"👍", "👌", "✅"}, {"👎", "❌"}

YES = THUMBS_UP | set("""
yes yeah yep yup ya y ok okay okey k sure fine correct
haan han haanji ha haa ji theek thik sahi bilkul zaroor
haudu howdu houdu hoodu sari aytu ayithu aagali
हाँ हां हा जी ठीक सही ओके बिल्कुल बिलकुल ज़रूर जरूर
ಹೌದು ಹೂಂ ಸರಿ ಆಯ್ತು ಆಯಿತು ಆಗಲಿ ಓಕೆ""".split())
NO = THUMBS_DOWN | set("""
no nope nah cancel stop dont not never forget leave
nahi nahin nai nahee mat chhodo chodo rehne
beda bedi illa bidi
नहीं नही मत ना रद्द
ಬೇಡ ಇಲ್ಲ""".split())
STOP = set("cancel stop dont never forget leave mat chhodo chodo rehne मत रद्द bidi".split())
# "Do it" and "tell them" agree when said alone, and only add weight next to a yes or a no.
DO = set("""
do go ahead send tell save proceed add approve
karo kardo kar karna bhejo bhej bata batao bolo bol
maadi madi maadu madu kalisi heli helu jodo jod serisi
करो कर कीजिए करना भेजो भेज बता बताओ
जोड़ो जोड़ ಮಾಡಿ ಮಾಡು ಕಳಿಸಿ ಕಳುಹಿಸಿ ಹೇಳಿ ಸೇರಿಸಿ""".split())
FILLER = set("""
please thanks thank you sir madam bro it that them this now na mind about
hai do dijiye do dena bhai bhaiya abhi hain
anna akka ree ri eega
प्लीज़ प्लीज दो दीजिए है भाई अभी धन्यवाद
ದಯವಿಟ್ಟು ಅಣ್ಣ ರೀ ಈಗ""".split())

# Only words that belong to one of the three: "hi", "me", "to", "main", "the" and "is" are left out where they mislead.
COMMON = {
    "en": set("""the is are not it was has have near under what which when who please can does did and but with this there
        third second first window door middle working broken leaking starting stopped making tell need any yesterday today list all show items machines repairs spend spent our
        send my your give want could would how why from for of i
        we a an new bought got sold brought broke fell down two""".split()),
    "hi": set("""hai hain nahi nahin nahee ho raha rahi rahe gaya gayi kya kab kaun kaunsa kahan kharab chalu chal band karo kardo
        haan haanji theek thik wala wali paas ke ka ki mein aur mera hua hui tha bhai pani awaaz aawaz bata batao dusra teesra
        pehla bilkul abhi kal aaj kyun mat
        saal mahina mahine hafta hafte pichle pichla pichli agle agla agli kis kiska kiski kiske kisne kisko kisi kitna kitne kitni kaise kaisa kaunsi konsa konsi
        ne se sabse zyada jyada kam ye yeh woh wo iska iski iske uska uski uske unka humne humara hamara hamare maine mujhe tum aap aapka chahiye bhi lekin magar
        agar toh kuch koi kharch kharcha paisa paise karna karne karte karta karein karenge kiya kiye diya diye liya liye dikhao batao batana bolo hogi hoga honge
        rakha rakhi rakhe rakhta naya naye nayi purana khatam toota tooti jaldi milega mila pata aaya aayi aaye aata aati aayega aayegi gaye khareeda kharida
        bijli kyu kyon kaam jaunga aaunga""".split()),
    "kn": set("""illa ide idya haudu howdu houdu beda sari agtilla aagtilla agilla aagilla agta barta bartilla bartide yaavaga
        yavaga yaava yava yenu enu hegide aagide agide ondu eradu mooru muru naalku kelsa maadi madi maadu madu hattira
        pakka neeru namma nimma eega ivattu nale hogide kettu kettide ninthu anna akka matte aytu saddu
        varsha tingalu tingala elli eshtu yaaru yaru yaake yake hechu hechchu kharchu aagiddu jothe jote beku bekagide bekaagide heli helu tilisi thilisi hosa
        haleya idu adu alli illi ella maadidru madidru maadiddu mugiyutte mugiyuttade barutte hogutte barthini hesaru yaavudu yavudu ivattina ninne
        naale bartini kooda aagtide agtide ideya ideyaa""".split()),
}

DANGER = re.compile(r"""\b(
    smok(e|es|ing|y) | spark(s|ing|ed)? (?!\s+plug) | (fire|flames?) (?!\s*(extinguisher|exit|alarm|drill|safety|door|noc|station))
    | on\s+fire | (?<!calorie\s)(?<!calories\s)(?<!fat\s)burn(s|t|ing|ed)? (?!\s+(calorie|fat)) | melt(s|ed|ing)? | short[\s-]?circuit\w* | overheat\w* | explo(de|des|ded|ding|sion) | blast(ed)?
    | gas\s+(is\s+)?(leak|smell)\w* | (leaking|smell(s)?\s+(of|like))\s+gas | (live|bare|naked|exposed)\s+wires?
    | gas\s+ki\s+(badbu|badboo|smell) | (wire|taar)\s+khul\w*
    | (?<!no\s)current\s+(is\s+)?(coming|leaking|passing|flowing|pass\s+ho) | tingl\w+ | blood (?!\s+(pressure|sugar)) | (not|cant|cannot|can't)\s+breath\w*
    | fell\s+(down|from) | (gir|gira)\s+(gaya|gayi|gaye|pada|padi) | bidd(aru|alu|anu|bitta|bittaru|bitlu) | bro(ke|ken)\s+(his|her|my|their)\s+(\w+\s+)?(finger|hand|arm|leg|foot|toe|head|wrist|ankle)
    | faint(ed|ing)? | unconscious | collapsed | electrocution
    | (he|she|i|someone|somebody|person|member|child|kid|man|woman|lady|guest|customer|boy|girl)\s+(just\s+|has\s+|have\s+)?(fell|fallen|slipped|tripped) (?!\s+(a|an|the|some)\b)
    | (finger|hand|arm|leg|foot|hair|shirt|dupatta|child|kid|someone|somebody|person)s? (?!\s+(press|dryer|drier|lock|curl|extension|rail|grip|wash|raise|weight|machine|bike|seat|room|gate|rest|pump|shower|towel)) \s+(\w+\s+){0,2}(stuck|caught|trapped|crushed|jammed)
    | (cut|crushed)\s+(his|her|my|their)\s+(\w+\s+)?(finger|hand|arm|leg|foot|toe|head)s?
    | (electric\s+)?shock(s|ed)? (?!\s+absorber) | injur(y|ed|ies) | hurt | bleeding | electrocuted
    | dhu(a|an|aan|wa|waan) | dhua+n? | chinga+ri(yan|yaan)? | aag | jhatka | chot | ghayal | khoon
    | (?<!light\s)(?<!batti\s)(?<!bulb\s)(?<!led\s)jal\s+(raha|rahi|gaya|gayi) | jalne | sutt(a|u|ide|hogide|hogi)\w* | current\s+(aa|aata|aati)\s+(raha|rahi|rahe|hai) | (kai|beralu|kaalu|kooda?lu)\s+sikk\w* | (ungli|haath|hath|pair|baal)\s+(\w+\s+)?(phas|phans|fas|kat|dab)\w*
    | current\s+(lag|lagta|laga|maar|hod|hodi|hodeetu|barta)\w*
    | kidi | benki | gaaya | pettu | pettagide | rakta | hogey | hoge\s+(bar|ba|aag|ag)\w*
    )\b""", re.IGNORECASE | re.VERBOSE)
DANGER_NATIVE = re.compile(r"धु[आँंए]|धूआ|चिंगारि|चिंगारी|चिनगारी|(^|\s)आग(\s|$|[।,.!?])|झटका|जलने|करंट|शॉक|गैस\s+(लीक|की\s+बदबू)|गिर\s+(गय|पड़)|(उंगली|उँगली|हाथ|पैर|बाल)\s+(फंस|फँस|कट|दब)|खून|ख़ून|बेहोश|चोट|घायल|जल\s+(रहा|रही|गया|गई)"
                           r"|" + tongues.DANGER +
                           r"|ಹೊಗೆ|ಕಿಡಿ|ಬೆಂಕಿ|ಶಾಕ್|ಕರೆಂಟ್\s+(ಹೊಡ|ಬರ್ತ|ಬರುತ್ತ)(?!.*ಇಲ್ಲ)|ಗ್ಯಾಸ್\s+ಲೀಕ್|ಬಿದ್ದ(ರು|ಳು|ನು)|(ಕೈ|ಕಾಲು|ಬೆರಳು)\s+ಸಿಕ್|ರಕ್ತ|ಗಾಯ(?!ಕ)|ಪೆಟ್ಟು|ಸುಟ್ಟ")

LATER = re.compile(r"\b(later|not\s+now|not\s+today|next\s+week|remind\s+me|baad\s+m(e|ein)|abhi\s+nah(i|in)|aamele|amele|nantara|eega\s+beda)\b|बाद\s+में|अभी\s+नहीं|ಆಮೇಲೆ|ನಂತರ|ಈಗ\s+ಬೇಡ", re.IGNORECASE)
SAFE = re.compile(r"\bsafe(ly)?\b|surakshit|\bsuraksh|सुरक्षित|सेफ|ಸುರಕ್ಷಿತ|ಸೇಫ್|\bdanger(ous)?\b|khatarnak|khatra|ख़?तरनाक|अपाय|ಅಪಾಯ|\bapaya", re.IGNORECASE)
ASKS = re.compile(r"\?|^\s*(is|are|can|could|will|should|may|kya|क्या)\b|\b(hai|kya|na|idya|ide|aa|alva)\s*$|(है|क्या|ना|ಇದೆಯಾ|ಇದ್ಯಾ|ತಾನೇ|ಅಲ್ವಾ)\s*$", re.IGNORECASE)
CALLS_SAFE = re.compile(r"\b(is|are|it's|its|(will|should|must)\s+be|looks?|seems?|perfectly|quite|completely)\s+(\w+\s+)?safe\b|\bsafe\s+(to|for|hai)\b|\byou\s+can\s+(safely\b|(keep|still|continue)\s+(to\s+)?(us|run|operat)\w*)"
                        r"|surakshit\s+hai|सुरक्षित\s+है|सेफ\s+है|ಸುರಕ್ಷಿತ(ವಾಗಿದೆ|\s+ಇದೆ)|ಸೇಫ್\s+ಇದೆ", re.IGNORECASE)
NO_DANGER = re.compile(r"\bno\s+danger\b|\b(not|isn.?t)\s+dangerous\b|\bnothing\s+to\s+worry\b", re.IGNORECASE)
NOT_SAFE = re.compile(r"\b(not|isn't|un|cannot|can't|never|until|nahi)\b|नहीं|ಅಲ್ಲ|ಇಲ್ಲ", re.IGNORECASE)

_DID = r"(saved|sent|reported|told|informed|notified|noted|asked|let|called|logged|registered|recorded|raised|forwarded|passed|added|booked|scheduled|contacted|messaged|created|submitted)"
CLAIMS_I = re.compile(
    rf"\b(i|we)(\s+have|'ve|\s+just|\s+already)*\s+{_DID}\b|\b(i|we)('ll|\s+will|\s+am\s+going\s+to)\s+(now\s+)?(tell|inform|send|report|save|notify|contact|call|log|register|let)\b"
    r"|\b(i|we)('m|'re|\s+am|\s+are)\s+(now\s+)?(saving|noting|adding|recording|sending|telling|reporting|informing|notifying|registering|logging)\b"
    r"|\b(maine|humne|main|hum)\b.*\b(bhej|bata|save|report|likh|note|darj)\w*\s*(kar\s*)?(diya|di|dunga|doonga|dungi|denge)\b"
    r"|\b(kalisiddene|kalisidde|kalisiddini|helidde|heliddene|heliddini|tilisiddene|report\s+maadiddene|save\s+maadiddene|maadiddini)\b"
    r"|(भेज|बता|दर्ज\s+कर|सेव\s+कर|रिपोर्ट\s+कर|सूचित\s+कर)\s*(दिया|दी|दूंगा|दूँगा)|ಕಳುಹಿಸಿದ್ದೇನೆ|ಕಳಿಸಿದ್ದೇನೆ|ತಿಳಿಸಿದ್ದೇನೆ|ಹೇಳಿದ್ದೇನೆ|ದಾಖಲಿಸಿದ್ದೇನೆ|ಮಾಡಿದ್ದೇನೆ", re.IGNORECASE)
CLAIMS_IT = re.compile(rf"\b(has|have)\s+(now\s+)?been\s+{_DID}\b|\b(is|are)\s+(now\s+)?(saved|sent|reported|registered|logged|recorded|noted)\b|^\W*(done|saved|sent|reported)\b"
                       r"|(दर्ज|रिपोर्ट|सेव)\s+(हो|कर)\s+(गई|गया|ली|दी)|ದಾಖಲಾಗಿದೆ|ಕಳುಹಿಸಲಾಗಿದೆ", re.IGNORECASE)

FIGURE = re.compile(r"(?<!\w)(\d|(no|zero|koi|yaav\w*)\s)", re.IGNORECASE)
TELLS = re.compile(r"\bi\b|\bmaine\b|\b(told|sent|informed|notified|asked|contacted|messaged|forwarded|passed|will|going\s+to|bhej\w*|bata\w*|kalis\w*|tilis\w*|hel(id|i)\w*)\b|'ll\b"
                   r"|मैंने|भेज|बता|सूचित|ಕಳ|ತಿಳಿಸ|ಹೇಳಿ|ನಾನು", re.IGNORECASE)
CONFIRMS = re.compile(r"\b(please\s+confirm|(awaiting|waiting\s+for)\s+your\s+(confirmation|approval|yes))\b", re.IGNORECASE)      # our own question asks that
NOTHING = re.compile(r"\b(no|nobody|nothing|none)\b", re.IGNORECASE)


def split(text: str) -> list[str]:
    """Lower case words without punctuation. An emoji is a word; skin tones do not matter."""
    text = unicodedata.normalize("NFC", text.lower()).replace("'", "").replace("’", "")
    out = []
    for ch in text:
        if ch in THUMBS_UP | THUMBS_DOWN:
            out.append(f" {ch} ")
        elif ch in "\ufe0f\u200d\u200c" or "\U0001f3fb" <= ch <= "\U0001f3ff":
            continue
        else:
            out.append(" " if unicodedata.category(ch)[0] in "PSZC" else ch)
    return "".join(out).split()


_nfc = lambda words: frozenset(unicodedata.normalize("NFC", w) for w in words)      # noqa: E731
YES, NO, DO, FILLER = _nfc(YES | set(tongues.YES)), _nfc(NO | set(tongues.NO)), _nfc(DO | set(tongues.DO)), _nfc(FILLER)
STOP = _nfc(STOP | set(tongues.STOP))


QUESTION = frozenset("?？؟")


def is_yes(text: str) -> bool:
    """A plain yes and nothing more. "yes but the hall one" is not, and "sure?" is a question."""
    said = set(split(text))
    return not set(text) & QUESTION and bool(said & (YES | DO)) and said <= YES | DO | FILLER


def is_no(text: str) -> bool:
    said = set(split(text))
    return not set(text) & QUESTION and bool(said & NO) and said <= NO | DO | FILLER


def stops(text: str) -> bool:
    """A "no" that means "leave it", and answers no question."""
    return is_no(text) and bool(set(split(text)) & STOP)


def later(text: str) -> bool:
    """Not now, but ask me again: not the same as no."""
    return bool(LATER.search(text)) and len(split(text)) <= 8 and "?" not in text


def language(text: str, before: str = "") -> str | None:
    """The language of these words, or None when it could be any ("ok", "T3"). `before`: the one they used until now."""
    native = {code: len(found.findall(text)) for code, found in tongues.NATIVE.items()}
    if any(native.values()):
        most = max(native, key=native.get)
        if most == "bn" and (tongues.ASSAMESE.search(text) or before == "as" and "র" not in text and len(split(text)) <= 2):
            return "as"
        if most == "hi" and (tongues.NEPALI.search(text) or before == "ne" and not tongues.HINDI.search(text)):
            return "ne"
        if most == "hi" and (tongues.MARATHI.search(text) or before == "mr" and not tongues.HINDI.search(text)):
            return "mr"
        return most
    said = split(text)
    hits = {code: sum(w in words for w in said) for code, words in COMMON.items()}
    best = max(("hi", "kn"), key=hits.get)
    if hits[best] and hits["hi"] != hits["kn"] and hits["en"] <= 2 * hits[best]:
        return best
    return "en" if hits["en"] and not hits[best] or hits["en"] > 2 * hits[best] else None


def in_own_letters(text: str) -> bool:
    return any(found.search(text) for found in tongues.NATIVE.values())


def danger(text: str) -> bool:
    text = unicodedata.normalize("NFC", text)
    return bool(DANGER.search(text) or DANGER_NATIVE.search(text) or peril.special(text))


def asks_if_safe(text: str) -> bool:
    return bool(SAFE.search(text) and ASKS.search(text))


def calls_it_safe(text: str) -> bool:
    """The model says that something is safe. It cannot know."""
    return bool(NO_DANGER.search(text)) or any(CALLS_SAFE.search(s) and not NOT_SAFE.search(s) for s in re.split(r"[.!,;\n।]", text))


def claims_done(text: str, looked_up: bool, counted: bool = False) -> bool:
    """The model says that it saved or sent something. Agents never do. After a look-up, "has been reported" may be a fact.
    counted: it was just given statistics, so "we reported 4 complaints" tells what this place did."""
    for said in re.split(r"(?<=[.!?।;])\s+|\n", text):
        if counted and FIGURE.search(said) and not TELLS.search(said):
            continue
        it = None if looked_up else CLAIMS_IT.search(said)
        if CLAIMS_I.search(said) or it and not NOTHING.search(said[:it.start()]):      # "no price has been recorded" claims nothing
            return True
    return False
