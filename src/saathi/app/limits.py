"""Nobody may send us more than we are ready to hold."""
from fastapi import HTTPException
from fastapi.responses import JSONResponse

MOST = 9_000_000                 # bytes; the biggest file we take is below this
TOO_BIG = "This is too big."


class BodyLimit:
    """Counts what arrives, for a length that is not told beforehand can be anything."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        told = dict(scope["headers"]).get(b"content-length", b"")
        if told.isdigit() and int(told) > MOST:
            return await JSONResponse({"detail": TOO_BIG}, 413)(scope, receive, send)
        got = 0

        async def counted():
            nonlocal got
            message = await receive()
            got += len(message.get("body", b""))
            if got > MOST:
                raise HTTPException(413, TOO_BIG)
            return message

        await self.app(scope, counted, send)
