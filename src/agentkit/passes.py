"""A short-lived pass: who somebody is, signed by us, so whoever carries it cannot change it."""
import base64
import hashlib
import hmac
import json
import time


def make(key: str, seconds: int, **who) -> str:
    body = base64.urlsafe_b64encode(json.dumps(who | {"until": int(time.time()) + seconds}).encode()).decode()
    return f"{body}.{_sign(key, body)}"


def read(key: str, token: str) -> dict | None:
    """What is in it, or None: not ours, changed or too old."""
    body, _, sign = token.partition(".")
    if not key or not token.isascii() or not hmac.compare_digest(sign, _sign(key, body)):
        return None
    who = json.loads(base64.urlsafe_b64decode(body))
    return who if who["until"] > time.time() else None


def _sign(key: str, body: str) -> str:
    return hmac.new(f"pass:{key}".encode(), body.encode(), hashlib.sha256).hexdigest()
