import logging

from agentkit import quiet


def test_an_error_is_logged_without_its_words(caplog):
    before = logging.getLogRecordFactory()
    quiet.install()
    try:
        for line, args in (("message %s failed", ("m1",)), ("100% broken", ())):
            try:
                raise ValueError("ravi's private words")
            except ValueError:
                logging.getLogger("x").exception(line, *args)
    finally:
        logging.setLogRecordFactory(before)
    assert "private" not in caplog.text and "Traceback" not in caplog.text
    assert "ValueError at test_quiet.py:" in caplog.text and "message m1 failed" in caplog.text and "100% broken" in caplog.text
