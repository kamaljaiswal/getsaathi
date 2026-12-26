"""Hours said as words: "chaar baje" is "4 baje", and "saadhe chaar baje" is "4:30 baje"."""
import re
import unicodedata

ONE_TO_12 = """one two three four five six seven eight nine ten eleven twelve
ek do teen chaar paanch chhe saat aath nau das gyarah barah
ondu eradu mooru naalku aidu aaru elu entu ombattu hattu hannondu hanneradu
एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह
एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा बारा
ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು ಏಳು ಎಂಟು ಒಂಬತ್ತು ಹತ್ತು ಹನ್ನೊಂದು ಹನ್ನೆರಡು
একটা দুটো তিনটে চারটে পাঁচটা ছটা সাতটা আটটা নটা দশটা এগারোটা বারোটা
এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ এগারো বারো
એક બે ત્રણ ચાર પાંચ છ સાત આઠ નવ દસ અગિયાર બાર
ਇੱਕ ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਛੇ ਸੱਤ ਅੱਠ ਨੌਂ ਦਸ ਗਿਆਰਾਂ ਬਾਰਾਂ
ஒரு இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது பத்து பதினொரு பன்னிரண்டு
ఒంటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది పదకొండు పన్నెండు
ഒരു രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത് പത്ത് പതിനൊന്ന് പന്ത്രണ്ട്
ایک دو تین چار پانچ چھ سات آٹھ نو دس گیارہ بارہ"""
MORE = {"char": 4, "panch": 5, "paach": 5, "che": 6, "chah": 6, "aat": 8, "dus": 10, "gyara": 11, "gyaarah": 11, "bara": 12, "baarah": 12, "पाँच": 5, "छः": 6, "छे": 6, "நாலு": 4, "அஞ்சு": 5}
HOURS = {unicodedata.normalize("NFC", w): n for row in ONE_TO_12.splitlines() for n, w in enumerate(row.split(), 1)} | MORE
QUARTERS = {unicodedata.normalize("NFC", w): minutes for minutes, words in {30: "sadhe saadhe sade साढ़े साढे साडे সাড়ে સાડા ਸਾਢੇ ساڑھے", 15: "sawa sava सवा সওয়া સવા ਸਵਾ سوا", -15: "paune pone पौने पावणे পৌনে પોણા ਪੌਣੇ پونے"}.items() for w in words.split()}
MARK = re.compile(r"(?:a\.?m\b|p\.?m\b|o.?clock|baje|bje|gante|बजे|ಗಂಟೆ)", re.IGNORECASE)
HALVES = re.compile(unicodedata.normalize("NFC", r"(?<!\S)(dedh|डेढ़|dhai|ढाई)\s+(?=baje|बजे)"), re.IGNORECASE)


def digits(text: str) -> str:
    """Only a number right before "baje" or "pm" is an hour. "Do din" and "two people" stay."""
    text = unicodedata.normalize("NFC", text)
    text = HALVES.sub(lambda m: "1:30 " if m[1].lower() not in ("dhai", "ढाई") else "2:30 ", text)
    words = text.split()
    for i, w in enumerate(words[:-1]):
        at = HOURS.get(w.lower()) or (int(w) if w.isdecimal() and int(w) <= 12 else None)
        if not at or not MARK.match(words[i + 1]):
            continue
        turn = QUARTERS.get(words[i - 1].lower(), 0) if i else 0
        minutes = (at * 60 + turn) % (13 * 60)
        words[i] = f"{minutes // 60}:{minutes % 60:02}" if turn else str(at)
    return " ".join(words)
