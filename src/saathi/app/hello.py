"""The first words of a call: hello, then straight to the one thing that is probably meant.

In every language the voice agent speaks, so nobody has to ask what it is for, or hear a list first."""
from agentkit.identity import Caller

PLAIN = "Namaste, main Saathi."        # when we cannot tell who it is
# hello; for the team and for a vendor: what follows if nothing waits, one thing does, or more ({thing} is then the oldest)
HELLO = {
    "en": ("Hello {name}, Saathi here.",
           ("What do you need?", "Is it about {thing}?", "{n} repairs are open. What do you need?"),
           ("No repair is waiting for you.", "Which day can you come for {thing}?", "{n} repairs are waiting. Which day can you come for {thing}?")),
    "hi": ("नमस्ते {name}, मैं साथी।",
           ("बताइए, क्या काम है?", "{thing} के बारे में बात करनी है?", "{n} काम बाकी हैं। बताइए, क्या काम है?"),
           ("आपके लिए कोई काम बाकी नहीं है।", "{thing} के लिए आप किस दिन आएँगे?", "{n} काम बाकी हैं। {thing} के लिए आप किस दिन आएँगे?")),
    "kn": ("ನಮಸ್ಕಾರ {name}, ನಾನು ಸಾಥಿ.",
           ("ಹೇಳಿ, ಏನಾಗಬೇಕು?", "{thing} ಬಗ್ಗೆ ಮಾತಾಡಬೇಕಾ?", "{n} ಕೆಲಸ ಬಾಕಿ ಇವೆ. ಹೇಳಿ, ಏನಾಗಬೇಕು?"),
           ("ನಿಮಗೆ ಯಾವ ಕೆಲಸವೂ ಬಾಕಿ ಇಲ್ಲ.", "{thing} ರಿಪೇರಿಗೆ ಯಾವ ದಿನ ಬರ್ತೀರಿ?", "{n} ಕೆಲಸ ಬಾಕಿ ಇವೆ. {thing} ರಿಪೇರಿಗೆ ಯಾವ ದಿನ ಬರ್ತೀರಿ?")),
    "bn": ("নমস্কার {name}, আমি সাথী।",
           ("বলুন, কী দরকার?", "{thing} নিয়ে কথা বলবেন?", "{n}টা কাজ বাকি আছে। বলুন, কী দরকার?"),
           ("আপনার কোনো কাজ বাকি নেই।", "{thing} সারাতে কোন দিন আসবেন?", "{n}টা কাজ বাকি আছে। {thing} সারাতে কোন দিন আসবেন?")),
    "mr": ("नमस्कार {name}, मी साथी.",
           ("सांगा, काय काम आहे?", "{thing} बद्दल बोलायचं आहे का?", "{n} कामं बाकी आहेत. सांगा, काय काम आहे?"),
           ("तुमचं कोणतंही काम बाकी नाही.", "{thing} साठी तुम्ही कोणत्या दिवशी याल?", "{n} कामं बाकी आहेत. {thing} साठी तुम्ही कोणत्या दिवशी याल?")),
    "ta": ("வணக்கம் {name}, நான் சாத்தி.",
           ("சொல்லுங்க, என்ன வேணும்?", "{thing} பத்தி பேசணுமா?", "{n} வேலை பாக்கி இருக்கு. சொல்லுங்க, என்ன வேணும்?"),
           ("உங்களுக்கு எந்த வேலையும் பாக்கி இல்லை.", "{thing} ரிப்பேருக்கு எந்த நாள் வருவீங்க?", "{n} வேலை பாக்கி இருக்கு. {thing} ரிப்பேருக்கு எந்த நாள் வருவீங்க?")),
    "te": ("నమస్కారం {name}, నేను సాథి.",
           ("చెప్పండి, ఏం కావాలి?", "{thing} గురించి మాట్లాడాలా?", "{n} పనులు మిగిలి ఉన్నాయి. చెప్పండి, ఏం కావాలి?"),
           ("మీకు ఏ పనీ మిగిలి లేదు.", "{thing} రిపేర్‌కు ఏ రోజు వస్తారు?", "{n} పనులు మిగిలి ఉన్నాయి. {thing} రిపేర్‌కు ఏ రోజు వస్తారు?")),
}


def greeting(me: Caller, jobs: list[str]) -> str:
    """By name, and about their own open work. Each job starts with the thing's name."""
    hello, team, vendor = HELLO.get(me.language[:2], HELLO["en"])
    after = (vendor if me.role == "vendor" else team)[min(len(jobs), 2)]
    return f"{hello} {after}".format(name=me.name, thing=jobs[0].split(":")[0] if jobs else "", n=len(jobs))
