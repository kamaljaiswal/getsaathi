"""Hands out the admin panel's own files, built from web/ beforehand. No data here: that comes from /api, after sign-in."""
import base64
import hashlib
import re
from functools import cache
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse

BUILT = Path(__file__).parents[3] / "web" / "out"
INLINE = re.compile(r"<script(?![^>]*\ssrc=)[^>]*>(.*?)</script>", re.S)
router = APIRouter()


@cache
def files() -> dict[str, Path]:
    """All there is, found once: a name that is not here is never looked up on the disk."""
    return {f.relative_to(BUILT).as_posix(): f for f in BUILT.rglob("*") if f.is_file()} if BUILT.is_dir() else {}


@cache
def headers(page: Path) -> dict[str, str]:
    """Only the scripts we built may run: each inline one is named by its hash."""
    hashes = {base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() for s in INLINE.findall(page.read_text())}
    scripts = " ".join(["'self'", *(f"'sha256-{h}'" for h in sorted(hashes))])
    return {"Content-Security-Policy": f"default-src 'none'; script-src {scripts}; style-src 'self'; font-src 'self'; img-src 'self' data:;"
                                       " connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-cache"}


@router.get("/admin")
async def door() -> RedirectResponse:
    return RedirectResponse("/admin/")


@router.api_route("/admin/{path:path}", methods=["GET", "HEAD"])
async def file(path: str) -> FileResponse:
    found = files().get(path) or files().get(f"{path.rstrip('/')}/index.html".lstrip("/"))
    if not found:
        raise HTTPException(404)
    if found.suffix == ".html":
        return FileResponse(found, headers=headers(found))
    fixed = path.startswith("_next/static/")             # their names change with their contents
    return FileResponse(found, headers={"Cache-Control": "public, max-age=31536000, immutable" if fixed else "no-cache", "X-Content-Type-Options": "nosniff"})
