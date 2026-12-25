"""The Indian languages we answer in: their letters, their short words for yes and no, and their words for danger.

Hindi and Kannada are also understood in English letters (words.py); the others only in their own letters.
Assamese shares Bengali's letters, and Marathi and Nepali share Hindi's: these are told apart by their words."""
import re

# code: (name, letters)
LETTERS = {
    "hi": ("Hindi", "\u0900-\u0963\u0966-\u097f"), "mr": ("Marathi", "\u0900-\u0963\u0966-\u097f"), "bn": ("Bengali", "\u0980-\u09ff"),
    "pa": ("Punjabi", "\u0a00-\u0a7f"), "gu": ("Gujarati", "\u0a80-\u0aff"), "od": ("Odia", "\u0b00-\u0b7f"), "ta": ("Tamil", "\u0b80-\u0bff"),
    "te": ("Telugu", "\u0c00-\u0c7f"), "kn": ("Kannada", "\u0c80-\u0cff"), "ml": ("Malayalam", "\u0d00-\u0d7f"),
    "ur": ("Urdu", "\u0600-\u06ff\u0750-\u077f"), "as": ("Assamese", "\u0980-\u09ff"), "ne": ("Nepali", "\u0900-\u0963\u0966-\u097f"),
}
NAMES = {"en": "English"} | {code: name for code, (name, _) in LETTERS.items()}
NATIVE = {code: re.compile(f"[{letters}]") for code, (_, letters) in LETTERS.items() if code not in ("mr", "as", "ne")}     # these share another's letters
AGENTS_WRITE = ("en", "hi", "kn")   # in these an agent answers itself. In the others it writes English, so our checks can read it

MARATHI = re.compile(r"(^|\s)(आहे|आहेत|आहोत|काय|कुठे|मला|झाला|झाली|झालं|होय|आणि|नको|नाही|पाहिजे|करा|तुम्ही)(?=\s|$|[।,.!?])|ळ")
NEPALI = re.compile(r"(^|\s)(छ|छु|छन्|छैन|भयो|भएको|भएन|गर्नुहोस्|गर्नुस्|भन्नुहोस्|मलाई|तपाईं|हुन्छ|होइन|पर्दैन|भइरहेको|बिग्रियो|\S+दैन)(?=\s|$|[।,.!?])")
ASSAMESE = re.compile(r"[ৰৱ]|(^|\s)(হৈছে|থকা|মই)(?=\s|$|[।,.!?])")        # two letters and a few words Bengali does not have
# A voice note is heard, not read: between languages that sound alike it does not change theirs
ALIKE = ({"hi", "ur"}, {"hi", "ne"}, {"bn", "as"})
HINDI = re.compile(r"(^|\s)(है|हैं|नहीं|क्या|कहाँ|कहां|और|करो|मुझे|गया|गयी|रहा|रही)(?=\s|$|[।,.!?])")

# yes and no on the buttons
BUTTONS = {"hi": ("हाँ", "नहीं"), "mr": ("होय", "नाही"), "bn": ("হ্যাঁ", "না"), "pa": ("ਹਾਂ", "ਨਹੀਂ"), "gu": ("હા", "ના"), "od": ("ହଁ", "ନା"),
           "ta": ("ஆம்", "வேண்டாம்"), "te": ("అవును", "వద్దు"), "kn": ("ಹೌದು", "ಬೇಡ"), "ml": ("അതെ", "വേണ്ട"),
           "ur": ("ہاں", "نہیں"), "as": ("হয়", "নহয়"), "ne": ("हो", "होइन")}
YES = """হ্যাঁ হা ঠিক আচ্ছা હા હાં બરાબર સારું അതെ ശരി ഓക്കെ ഉവ്വ് हो होय बरोबर चालेल ହଁ ଠିକ୍ ହଉ ਹਾਂ ਹਾਂਜੀ ਜੀ ਠੀਕ ਸਹੀ ઠીક
ஆம் ஆமா ஆமாம் சரி ஓகே అవును సరే ఓకే ہاں جی ٹھیک صحیح اوکے হয় হব हुन्छ""".split()
NO = "না ના નહીં નહિ വേണ്ട അല്ല ഇല്ല नको नाही ନା ନାହିଁ ਨਹੀਂ ਨਾ வேண்டாம் இல்லை இல்ல వద్దు కాదు లేదు نہیں نہ مت নহয় নালাগে होइन पर्दैन".split()
STOP = "വേണ്ട नको வேண்டாம் వద్దు مت নালাগে पर्दैन".split()
DO = """করুন করো বলুন পাঠান કરો કહો મોકલો ചെയ്യൂ പറയൂ അയക്കൂ करा सांगा पाठवा କରନ୍ତୁ କୁହନ୍ତୁ ପଠାନ୍ତୁ ਕਰੋ ਦੱਸੋ ਭੇਜੋ
செய்யுங்கள் செய்ங்க பண்ணுங்க சொல்லுங்கள் அனுப்புங்கள் చేయండి చెప్పండి పంపండి کریں کرو بتائیں بھیجیں بھیج دیں
কৰক কওক পঠিয়াওক गर्नुहोस् भन्नुहोस् पठाउनुहोस्""".split()

_END = r"(?=\s|$|[।,.!?])"
DANGER = (r"ধোঁয়া|ধোয়া|আগুন|স্ফুলিঙ্গ|শক\s+লাগ|গ্যাস\s+লিক|রক্ত|আহত|অজ্ঞান"
          rf"|ધુમાડ|(^|\s)આગ{_END}|તણખા|કરંટ|શોક\s+લાગ|ગેસ\s+લીક|લોહી|ઘાયલ|બેભાન"
          rf"|പുക|(^|\s)തീ{_END}|തീപിടി|തീപ്പൊരി|ഷോക്ക്|ഗ്യാസ്\s+ലീക്ക്|രക്തം|ചോര|പരിക്ക്|ബോധം\s+(പോ|കെട്ട)"
          rf"|(^|\s)धूर{_END}|ठिणग|गॅस\s+(लीक|गळती)|रक्त|जखमी|बेशुद्ध|जळ(त|ण्याचा)"
          r"|ଧୂଆଁ|ନିଆଁ|ସ୍ପାର୍କ|ଶକ୍\s+ଲାଗ|ଗ୍ୟାସ୍\s+ଲିକ୍|ରକ୍ତ|ଆହତ"
          rf"|ਧੂੰਆ|(^|\s)ਅੱਗ{_END}|ਚੰਗਿਆੜ|ਕਰੰਟ|ਝਟਕਾ|ਗੈਸ\s+ਲੀਕ|ਖੂਨ|ਜ਼ਖ਼?ਮੀ|ਬੇਹੋਸ਼"
          rf"|புகை(?!ப்பட)|(^|\s)தீ{_END}|தீப்பிடி|தீப்பொறி|ஷாக்|கரண்ட்\s+அடி|(எரிவாயு|கேஸ்)\s+(கசி|லீக்)|ரத்தம்|இரத்தம்|காயம்|மயக்க"
          r"|دھواں|دھوئیں|(^|\s)آگ(?=\s|$|[۔،.!?؟])|چنگاری|کرنٹ|جھٹکا|گیس\s+(لیک|کی\s+بدبو)|خون|زخمی|بے\s*ہوش|جل\s+(رہا|رہی|گیا|گئی)"
          rf"|ধোঁৱা|(^|\s)জুই|স্ফুলিং|কাৰেণ্ট|গেছ\s+লিক|তেজ\s+ওলা|আঘাত|অচেতন"
          r"|धुवाँ|धुँवा|आगो|झिल्का|करेन्ट|ग्यास\s+(लिक|चुहा)|रगत|घाइते|बेहोस"
          r"|పొగ|మంటలు|నిప్పు|షాక్|కరెంట్\s+(షాక్|కొట్ట)|గ్యాస్\s+లీక్|రక్తం|గాయ|స్పృహ\s+తప్ప")
