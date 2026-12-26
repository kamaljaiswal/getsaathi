"""The words for days and hours in the letters of every language we hear, turned into the few that days.py reads.

A word counts by how it starts, as most of these languages add endings to it. "=" after a word: only the whole word."""
import re
import unicodedata

WORDS = {
    "tomorrow": "কাল= কালকে= কালই= আগামীকাল কাইলৈ उद्या भोलि કાલે= આવતીકાલ ਕੱਲ੍ਹ= ਕੱਲ= ਭਲਕੇ କାଲି= ଆସନ୍ତାକାଲି நாளை రేప നാളെ کل= کَل=",
    "today": "আজ আজি आज= आजै= આજ= આજે= ਅੱਜ ଆଜି இன்று இன்னை இன்னிக்கு నేడు ఇవాళ ఈరోజు ഇന്ന് آج=",
    "parso": "পরশু পৰহি परवा= पर्सि પરમદિવસ પરસો ਪਰਸੋਂ ପଅରଦିନ ପରଦିନ மறுநாள் ఎల్లుండి മറ്റന്നാ پرسوں",
    "yesterday": "গতকাল কালি= काल= हिजो ગઈકાલ ગઇકાલ ଗତକାଲି நேற்று నిన్న ഇന്നലെ",
    "monday": "সোমবার সোমবাৰ सोमवार सोमबार સોમવાર ਸੋਮਵਾਰ ସୋମବାର திங்கள் திங்கட் సోమవార തിങ്ക پیر= سوموار",
    "tuesday": "মঙ্গলবার মঙলবাৰ মঙ্গলবাৰ मंगळवार मङ्गलबार मंगलबार મંગળવાર ਮੰਗਲਵਾਰ ମଙ୍ଗଳବାର செவ்வா మంగళవార ചൊവ്വ منگل",
    "wednesday": "বুধবার বুধবাৰ बुधवार बुधबार બુધવાર ਬੁੱਧਵਾਰ ਬੁਧਵਾਰ ବୁଧବାର புதன் బుధవార ബുധ بدھ",
    "thursday": "বৃহস্পতিবার বৃহস্পতিবাৰ गुरुवार गुरूवार बिहीबार बिहिबार ગુરુવાર ગુરૂવાર ਵੀਰਵਾਰ ਵੀਰਵਾਰ ଗୁରୁବାର வியாழ గురువార വ്യാഴ جمعرات",
    "friday": "শুক্রবার শুক্ৰবাৰ শুকুৰবাৰ शुक्रवार शुक्रबार શુક્રવાર ਸ਼ੁੱਕਰਵਾਰ ਸ਼ੁਕਰਵਾਰ ଶୁକ୍ରବାର வெள்ளி శుక్రవార വെള്ളി جمعہ جمعے",
    "saturday": "শনিবার শনিবাৰ शनिवार शनिबार શનિવાર ਸ਼ਨੀਵਾਰ ਸ਼ਨਿੱਚਰਵਾਰ ਸ਼ਨਿਚਰਵਾਰ ଶନିବାର சனி శనివార ശനി سنیچر ہفتہ=",
    "sunday": "রবিবার ৰবিবাৰ দেওবাৰ रविवार आइतबार રવિવાર ਐਤਵਾਰ ରବିବାର ஞாயி ఆదివార ഞായ اتوار",
    "subah": "সকাল পুৱা ৰাতিপুৱা सकाळ बिहान સવાર ਸਵੇਰ ସକାଳ காலை ఉదయ పొద్దున രാവിലെ صبح",
    "dopahar": "দুপুর দুপৰ दुपार दिउँसो બપોર ਦੁਪਹਿਰ ଦ୍ୱିପ୍ରହର ଖରାବେଳେ மதிய மத்தியான மதியான మధ్యాహ్న ഉച്ച دوپہر",
    "shaam": "বিকেল বিকাল সন্ধ্যা সন্ধে রাত আবেলি গধূলি সন্ধিয়া ৰাতি= संध्याकाळ सायंकाळ रात्री साँझ साझ= बेलुका સાંજ રાત ਸ਼ਾਮ ਰਾਤ ଅପରାହ୍ନ ଉପରବେଳା ଉପରଓଳି ସନ୍ଧ୍ୟା ରାତି மாலை சாயங்கால சாயந்திர இரவு "
             "సాయంత్ర రాత్రి വൈകുന്നേര വൈകിട്ട് വൈകീട്ട് രാത്രി شام رات",
    "baje": "টায় টার= ঘটিকা বজাত বজে= টাত= वाज વાગ્ય વાગે ਵਜੇ ଟାରେ ଟାବେଳେ மணி గంట മണി بجے",
    "tareekh": "তারিখ তাৰিখ तारखे तारखेला તારીખ ਤਾਰੀਖ਼ ਤਾਰੀਖ ତାରିଖ தேதி తేదీ తారీఖు തീയതി തീയ്യതി تاریخ",
    "december": "ডিসেম্বর ডিচেম্বৰ डिसेंबर डिसेम्बर ડિસેમ્બર ਦਸੰਬਰ ଡିସେମ୍ବର டிசம்ப డిసెంబ ഡിസംബ دسمبر",
    "january": "জানুয়ারি জানুৱাৰী जानेवारी जनवरी જાન્યુઆરી ਜਨਵਰੀ ଜାନୁଆରୀ ஜனவரி జనవరి ജനുവരി جنوری",
    "february": "ফেব্রুয়ারি ফেব্ৰুৱাৰী फेब्रुवारी फेब्रुअरी ફેબ્રુઆરી ਫਰਵਰੀ ਫ਼ਰਵਰੀ ଫେବୃଆରୀ பிப்ரவரி ఫిబ్రవరి ഫെബ്രുവരി فروری",
    # they cannot come, or it was before: no day is read, and we ask
    "not": "भोलिपल्ट না= নয়= নেই= নাই= পারবনা নোৱাৰ নহয় আসছি= नाही नको= छैन सक्दिन आउँदिन होइन ના= નહીં નહિ નથી ਨਾ= ਨਹੀਂ ନା= ନାହିଁ ନାହି ପାରିବିନି இல்ல முடியாது மாட்ட வரல రాలే కుదర లేను= లేదు= కాదు= വരില്ല പറ്റില്ല കഴിയില്ല ഇല്ല "
           "نہیں نہ= এসেছ গিয়েছ গেছ வந்தே வந்தோ వచ్చాన ਆਇਆ= ਗਿਆ= આવ્યો= ગયો= آیا= گیا= تھا= आलो= आलेलो होतो= വന്നു= ଆସିଥିଲ",
}
PHRASES = {"parso": "நாளை மறுநாள்|நாளைக்கு மறுநாள்|நாளை மறுதினம்|ನಾಳೆ ಮಾರನೇ|আগামী পরশু", "today": "ఈ రోజు|ఈ రోజే"}
BARE = {"টা", "ଟା"}               # "4টা" is an hour next to "in the evening", and a number of things without it
SIGNS = re.compile("[\u200b-\u200d]")
WORD = re.compile("[^\\s\\d!-/:-@A-Za-z\\[-`{-~\u0964\u060c\u06d4\u061f\u2026\u2018\u2019\u201c\u201d\u2013\u2014]+")
GLUED = re.compile("(?<=\\d)-(?=[^\\s\\d!-~])")      # "10-ଟାରେ"
AT_THE_END = re.compile(unicodedata.normalize("NFC", "(এক|দুই|দু|তিন|চার|পাঁচ|ছয়|ছ|সাত|আট|নয়|ন|দশ|এগারো|এগার|বারো|বার)(টায়)"))
STOPS = str.maketrans("\u060c\u06d4\u061f", ",.?")


def _clean(text: str) -> str:
    return SIGNS.sub("", unicodedata.normalize("NFC", text))


WHOLE = {w[:-1]: plain for plain, words in WORDS.items() for w in _clean(words).split() if w.endswith("=")}
STARTS = sorted(((w, plain) for plain, words in WORDS.items() for w in _clean(words).split() if not w.endswith("=")), key=lambda x: -len(x[0]))
SAID = [(re.compile(_clean(words)), plain) for plain, words in PHRASES.items()]


def simple(text: str) -> str:
    """"কালকে 4টায় যাবো" is "tomorrow 4 baje যাবো". What it does not know stays."""
    if text.isascii():
        return text
    text = AT_THE_END.sub(r"\1 \2", GLUED.sub(" ", text))
    text = "".join(str(unicodedata.digit(ch)) if ch.isdecimal() else ch for ch in _clean(text).translate(STOPS))
    for said, plain in SAID:
        text = said.sub(f" {plain} ", text)
    out = WORD.sub(lambda m: f" {_one(m[0])} ", text)
    if {"subah", "dopahar", "shaam"} & set(out.split()):
        out = " ".join("baje" if w in BARE else w for w in out.split())
    return out


def _one(word: str) -> str:
    return WHOLE.get(word) or next((plain for start, plain in STARTS if word.startswith(start)), word)
