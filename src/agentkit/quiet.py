"""Errors without people's words. A database error, for one, repeats the row it could not save."""
import logging
import traceback

_plain = logging.getLogRecordFactory()


def where(e: BaseException) -> str:
    """"ValueError at steps.py:120", and what it came from."""
    last = traceback.extract_tb(e.__traceback__)[-3:]
    place = " < ".join(f"{f.filename.rsplit('/', 1)[-1]}:{f.lineno}" for f in reversed(last)) or "unknown place"
    cause = e.__cause__ or e.__context__
    return f"{type(e).__name__} at {place}" + (f", from {type(cause).__name__}" if cause else "")


def _record(name, level, file, line, message, args, error, *rest, **more):
    if error and error[1]:
        message, args, error = "%s | " + str(message).replace("%", "%%") if not args else "%s | " + str(message), (where(error[1]), *_many(args)), None
    return _plain(name, level, file, line, message, args, error, *rest, **more)


def _many(args) -> tuple:
    return args if isinstance(args, tuple) else (args,)


def install() -> None:
    """From now on every log line, ours or a library's, says where an error was and not what was in it."""
    logging.setLogRecordFactory(_record)
