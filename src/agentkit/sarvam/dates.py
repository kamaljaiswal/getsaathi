"""Days and months that a translation left in English, in the letters of the language: "Sunday, 27th December" is "রবিবার, 27 ডিসেম্বর"."""
import re

DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
MONTHS = "January February March April May June July August September October November December".split()
OWN = {
    "bn": ("সোমবার মঙ্গলবার বুধবার বৃহস্পতিবার শুক্রবার শনিবার রবিবার", "জানুয়ারি ফেব্রুয়ারি মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর"),
    "mr": ("सोमवार मंगळवार बुधवार गुरुवार शुक्रवार शनिवार रविवार", "जानेवारी फेब्रुवारी मार्च एप्रिल मे जून जुलै ऑगस्ट सप्टेंबर ऑक्टोबर नोव्हेंबर डिसेंबर"),
    "gu": ("સોમવાર મંગળવાર બુધવાર ગુરુવાર શુક્રવાર શનિવાર રવિવાર", "જાન્યુઆરી ફેબ્રુઆરી માર્ચ એપ્રિલ મે જૂન જુલાઈ ઑગસ્ટ સપ્ટેમ્બર ઑક્ટોબર નવેમ્બર ડિસેમ્બર"),
    "pa": ("ਸੋਮਵਾਰ ਮੰਗਲਵਾਰ ਬੁੱਧਵਾਰ ਵੀਰਵਾਰ ਸ਼ੁੱਕਰਵਾਰ ਸ਼ਨੀਵਾਰ ਐਤਵਾਰ", "ਜਨਵਰੀ ਫਰਵਰੀ ਮਾਰਚ ਅਪ੍ਰੈਲ ਮਈ ਜੂਨ ਜੁਲਾਈ ਅਗਸਤ ਸਤੰਬਰ ਅਕਤੂਬਰ ਨਵੰਬਰ ਦਸੰਬਰ"),
    "od": ("ସୋମବାର ମଙ୍ଗଳବାର ବୁଧବାର ଗୁରୁବାର ଶୁକ୍ରବାର ଶନିବାର ରବିବାର", "ଜାନୁଆରୀ ଫେବୃଆରୀ ମାର୍ଚ୍ଚ ଅପ୍ରେଲ ମଇ ଜୁନ ଜୁଲାଇ ଅଗଷ୍ଟ ସେପ୍ଟେମ୍ବର ଅକ୍ଟୋବର ନଭେମ୍ବର ଡିସେମ୍ବର"),
    "te": ("సోమవారం మంగళవారం బుధవారం గురువారం శుక్రవారం శనివారం ఆదివారం", "జనవరి ఫిబ్రవరి మార్చి ఏప్రిల్ మే జూన్ జూలై ఆగస్టు సెప్టెంబర్ అక్టోబర్ నవంబర్ డిసెంబర్"),
}
DAY = re.compile(rf"\b({'|'.join(DAYS)})\b")
DATE = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(\s+)({'|'.join(MONTHS)})\b")       # only next to a number: "May" is also a word
TURNED = re.compile(rf"\b({'|'.join(MONTHS)})(\s+\d{{1,2}})(?:st|nd|rd|th)?\b")


def own(text: str, language: str) -> str:
    if language not in OWN:
        return text
    days, months = (names.split() for names in OWN[language])
    text = DATE.sub(lambda m: f"{m[1]}{m[2]}{months[MONTHS.index(m[3])]}", text)
    text = TURNED.sub(lambda m: f"{months[MONTHS.index(m[1])]}{m[2]}", text)
    return DAY.sub(lambda m: days[DAYS.index(m[1])], text)
