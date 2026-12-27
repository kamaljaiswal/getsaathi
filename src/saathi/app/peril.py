"""What kind of danger it is. Most need the thing switched off. For somebody shut in, or kept alive by it, that is the wrong advice."""
import re

_WHO = r"(someone|somebody|some\s+one|people|persons?|child(ren)?|kids?|man|woman|lady|guests?|visitors?|koi|log|baccha|bachcha|hum|yaro|yaaro|yaru|yaaru|jana)"
_ROOM = r"(lift|elevator|cabin|room|toilet|bathroom|washroom|cellar|basement|store|freezer|vault)"
_SHUT = r"(stuck|trapped|locked\s+in(side)?|phas\w*|phans\w*|fas[aie]\w*|fas\s+ga\w+|sikk\w*|sikhak\w*)"
_NEAR = r"(\W+(?!wait)\w+){0,4}?\W+"
_IN = r"(\W+ke)?\W+(mein|me|andar|olage|olagade|nalli)"
TRAPPED = re.compile(rf"\b{_ROOM}\b.*\b{_WHO}{_NEAR}{_SHUT}\b|\b{_WHO}{_NEAR}{_SHUT}\b.*\b{_ROOM}\b|\b{_WHO}{_NEAR}{_ROOM}{_IN}{_NEAR}{_SHUT}\b"
                     rf"|\b(trapped|stuck|locked)\s+(in|inside)\s+(the\s+|a\s+|our\s+)?(\w+\s+)?{_ROOM}\b"
                     r"|(लिफ्ट|लिफ़्ट|कमरे|बाथरूम).*(फंस|फँस)|(कोई|लोग|बच्चा|बच्चे|हम).*(फंस|फँस).*(लिफ्ट|लिफ़्ट|कमरे|बाथरूम)|(ಲಿಫ್ಟ್|ರೂಮ್|ಕೋಣೆ).*(ಯಾರೋ|ಜನ|ಮಗು|ನಾವು|ನಾನು).*ಸಿಕ್", re.IGNORECASE)
_PATIENT = (r"(\b(patients?(?!\s+(monitor|bed|lift|chair|trolley|table|file|record|room|care))|mareez|mariz|rogi)\b"
            r"|मरीज|मरीज़|पेशेंट|रोगी|ರೋಗಿ|ಪೇಷಂಟ್|ಪೇಶಂಟ್)")
_ON = (r"(\b(lag[aei]|on\s+(it|this|that)|attached|connected|hooked|depend\w*|using\s+it|inside|under)\b|लगा|लगे|लगी|ಹಾಕಿ|ಇದ್ದಾರೆ)")
PATIENT = re.compile(_PATIENT, re.IGNORECASE)
KEPT_ALIVE = re.compile(rf"{_PATIENT}.{{0,40}}{_ON}|{_ON}.{{0,25}}{_PATIENT}|\blife[\s-]support\b", re.IGNORECASE)
OWN = {                          # kind: what they are told, and what the managers hear that we told them
    "trapped": ("Keep talking to the person inside and keep them calm. Do not force the door. Call emergency help and whoever looks after it now.",
                "I asked them to keep the person calm, not to force the door, and to call for help."),
    "life": ("Stay with the patient and call a doctor or nurse now. Do not switch it off yourself. If there is fire or smoke, get people away first.",
             "I asked them to stay with the patient, call a doctor, and not switch it off."),
    "danger": ("Please stop using it, switch it off if that is safe, and keep people away.", "I asked them to stop using it and keep people away.")}
WARNINGS = frozenset(said for said, _ in OWN.values())


def special(text: str) -> str | None:
    """Told by these words alone, whatever else is in the message."""
    return "life" if KEPT_ALIVE.search(text) else "trapped" if TRAPPED.search(text) else None


def kind(text: str) -> str:
    """Of a message that is about a danger."""
    return special(text) or ("life" if PATIENT.search(text) else "danger")


def warning(text: str) -> str:
    return OWN[kind(text)][0]


def alarm(text: str) -> str:
    return OWN[kind(text)][1]
