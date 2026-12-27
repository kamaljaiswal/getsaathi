"""Words read aloud, with Sarvam Bulbul. Each language has a voice of its own."""
import base64
import os

import httpx

URL = "https://api.sarvam.ai/text-to-speech"
SECONDS = 20
MOST = 2500         # characters, the most Sarvam takes. A longer text is cut at the end of a sentence
# our code for a language: Sarvam's code, and a voice
VOICES = {"en": ("en-IN", "ishita_en_customer"), "hi": ("hi-IN", "kavya_hi_conversational"), "kn": ("kn-IN", "sahana_kn_customer"),
          "bn": ("bn-IN", "roopa_bn_conversational"), "gu": ("gu-IN", "pooja_gu_customer"), "mr": ("mr-IN", "ishita_mr_conversational"),
          "pa": ("pa-IN", "harpreet_pa_narration"), "ta": ("ta-IN", "nila_ta_customer"), "te": ("te-IN", "bindu_te_customer"),
          "ml": ("ml-IN", "anagha_ml_companion"), "od": ("od-IN", "subhashree_or_customer")}


class Unsaid(Exception):
    """It could not be read aloud. It never carries the words."""


def short(text: str) -> str:
    if len(text) <= MOST:
        return text
    cut = text[:MOST]
    end = max(cut.rfind(mark) for mark in (". ", "? ", "। ", "\n"))
    return cut[:end + 1] if end > 0 else cut


class Bulbul:
    def __init__(self, transport=None):
        self.transport = transport

    async def __call__(self, text: str, language: str) -> bytes:
        """The sound of it, as MP3."""
        code, voice = VOICES[language]
        body = {"text": short(text), "language_code": code, "speaker": voice, "model": "bulbul:v4-flash",
                "output_audio_codec": "mp3", "enable_preprocessing": True}
        try:
            async with httpx.AsyncClient(timeout=SECONDS, transport=self.transport) as http:
                got = await http.post(URL, headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}, json=body)
            got.raise_for_status()
            sound = base64.b64decode(got.json()["audios"][0], validate=True)
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as e:
            raise Unsaid(type(e).__name__) from None
        if not sound:
            raise Unsaid("no sound")
        return sound
