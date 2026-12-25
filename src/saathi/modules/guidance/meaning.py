"""Searching by meaning, when the app has switched it on. Without it, or when it fails, keywords still find things."""
import logging

log = logging.getLogger("saathi")
_model = None


def use(model) -> None:
    """The real app gives the model; tests and the terminal checks leave it off."""
    global _model
    _model = model


async def of_question(words: str) -> list[float] | None:
    if not _model or not words.strip():
        return None
    try:
        return await _model.question(words)
    except Exception as e:                       # its words may hold the question: only the kind is logged
        log.warning("a question was not embedded: %s", type(e).__name__)
        return None


async def of_passages(title: str, parts: list[str]) -> list[list[float]] | None:
    if not _model:
        return None
    try:
        return await _model.passages(title, parts)
    except Exception as e:
        log.warning("a document was not embedded: %s", type(e).__name__)
        return None


def on() -> bool:
    return bool(_model)
