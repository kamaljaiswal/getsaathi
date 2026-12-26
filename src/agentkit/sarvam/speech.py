"""What somebody says in a voice note, in the letters of the language they spoke, with Sarvam Saaras."""
import os

import httpx

URL = "https://api.sarvam.ai/speech-to-text"
SECONDS = 20


class Unheard(Exception):
    """It could not be turned into words. It never carries what was said."""


class Saaras:
    """One request takes up to 30 seconds of sound."""

    def __init__(self, transport=None):
        self.transport = transport

    async def __call__(self, sound: bytes) -> str:
        try:
            async with httpx.AsyncClient(timeout=SECONDS, transport=self.transport) as http:
                got = await http.post(URL, headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]},
                                      files={"file": ("note.wav", sound, "audio/wav") if sound.startswith(b"RIFF") else ("note.ogg", sound, "audio/ogg")}, data={"model": "saaras:v4", "language_code": "unknown"})
            got.raise_for_status()
            said = " ".join(got.json()["transcript"].split())
        except (httpx.HTTPError, KeyError, ValueError, AttributeError) as e:
            raise Unheard(type(e).__name__) from None
        if not said:
            raise Unheard("no words")
        return said
