import importlib
import logging
import sys


def _load_exception_handler(monkeypatch, extra_env=None):
    extra_env = extra_env or {}
    required_env = {
        "ARK_TRADE_FILE_URL": "https://example.com/file.xls",
        "RABBITMQ_URL": "amqp://guest:guest@localhost/",
        "RABBITMQ_EXCHANGE": "ark.trades",
        "RABBITMQ_QUEUE": "ark.trades",
        "RABBITMQ_ROUTING_KEY": "ark.trades",
    }
    for key, value in {**required_env, **extra_env}.items():
        monkeypatch.setenv(key, value)

    import ark_scraper_collector.config as config
    import ark_scraper_collector.logger.exception_handler as exception_handler

    importlib.reload(config)
    importlib.reload(exception_handler)
    return exception_handler


def test_send_exception_email_skips_without_mailer_config(monkeypatch) -> None:
    exception_handler = _load_exception_handler(monkeypatch)

    def fake_post(*_args, **_kwargs):
        raise AssertionError("requests.post should not be called")

    monkeypatch.setattr(exception_handler.requests, "post", fake_post)

    exception_handler.send_exception_email(ValueError, ValueError("boom"), None)


def test_send_exception_email_uses_bearer_key(monkeypatch) -> None:
    exception_handler = _load_exception_handler(
        monkeypatch,
        {
            "TO_EMAILS": "dev@example.com",
            "MAILER_API_URL": "https://mailer.example.com/send",
            "MAILER_API_KEY": "secret-key",
        },
    )

    captured = {}

    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

    def fake_post(url, json, headers, timeout):
        captured["url"] = url
        captured["headers"] = headers
        return DummyResponse()

    monkeypatch.setattr(exception_handler.requests, "post", fake_post)

    exception_handler.send_exception_email(RuntimeError, RuntimeError("boom"), None)

    assert captured["headers"]["Authorization"] == "Bearer secret-key"


def test_send_exception_email_redacts_by_default(monkeypatch) -> None:
    exception_handler = _load_exception_handler(
        monkeypatch,
        {
            "TO_EMAILS": "dev@example.com",
            "MAILER_API_URL": "https://mailer.example.com/send",
        },
    )

    captured = {}

    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

    def fake_post(_url, json, headers, timeout):
        captured["payload"] = json
        return DummyResponse()

    monkeypatch.setattr(exception_handler.requests, "post", fake_post)

    try:
        raise RuntimeError(
            "boom amqp://user:secret@localhost/ token=abc api_key=def Bearer xyz"
        )
    except RuntimeError as exc:
        exc_type, exc_value, exc_tb = sys.exc_info()
        exception_handler.send_exception_email(exc_type, exc_value, exc_tb)

    body = captured["payload"]["body"]
    assert "amqp://user:********@localhost/" in body
    assert "token=********" in body
    assert "api_key=********" in body
    assert "Bearer ********" in body
    assert "Traceback" not in body


def test_send_exception_email_includes_traceback_when_enabled(monkeypatch) -> None:
    exception_handler = _load_exception_handler(
        monkeypatch,
        {
            "TO_EMAILS": "dev@example.com",
            "MAILER_API_URL": "https://mailer.example.com/send",
            "MAILER_INCLUDE_TRACEBACK": "true",
        },
    )

    captured = {}

    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

    def fake_post(_url, json, headers, timeout):
        captured["payload"] = json
        return DummyResponse()

    monkeypatch.setattr(exception_handler.requests, "post", fake_post)

    try:
        raise RuntimeError("boom")
    except RuntimeError as exc:
        exc_type, exc_value, exc_tb = sys.exc_info()
        exception_handler.send_exception_email(exc_type, exc_value, exc_tb)

    body = captured["payload"]["body"]
    assert "Traceback" in body


def test_send_exception_email_logs_request_exception(monkeypatch, caplog) -> None:
    exception_handler = _load_exception_handler(
        monkeypatch,
        {
            "TO_EMAILS": "dev@example.com",
            "MAILER_API_URL": "https://mailer.example.com/send",
        },
    )

    def fake_post(*_args, **_kwargs):
        raise exception_handler.requests.RequestException("boom")

    monkeypatch.setattr(exception_handler.requests, "post", fake_post)

    with caplog.at_level(logging.ERROR):
        exception_handler.send_exception_email(RuntimeError, RuntimeError("boom"), None)

    assert "Failed to send exception email" in caplog.text


def test_handle_exception_delegates_to_sender(monkeypatch) -> None:
    exception_handler = _load_exception_handler(monkeypatch)

    captured = {}

    def fake_send(exc_type, exc_value, exc_traceback):
        captured["args"] = (exc_type, exc_value, exc_traceback)

    monkeypatch.setattr(exception_handler, "send_exception_email", fake_send)

    exc = ValueError("boom")
    exception_handler.handle_exception(ValueError, exc, None)

    assert captured["args"] == (ValueError, exc, None)


def test_email_exception_handler_emits_on_exc_info(monkeypatch) -> None:
    exception_handler = _load_exception_handler(monkeypatch)

    captured = {}

    def fake_send(exc_type, exc_value, exc_traceback):
        captured["args"] = (exc_type, exc_value, exc_traceback)

    monkeypatch.setattr(exception_handler, "send_exception_email", fake_send)

    handler = exception_handler.EmailExceptionHandler()
    exc = RuntimeError("boom")
    record = logging.LogRecord(
        name="test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="error",
        args=(),
        exc_info=(RuntimeError, exc, None),
    )

    handler.emit(record)

    assert captured["args"] == (RuntimeError, exc, None)
    assert getattr(exc, "_email_sent", False) is True


def test_handle_exception_skips_if_already_emailed(monkeypatch) -> None:
    exception_handler = _load_exception_handler(monkeypatch)

    def fake_send(*_args, **_kwargs):
        raise AssertionError("send_exception_email should not be called")

    monkeypatch.setattr(exception_handler, "send_exception_email", fake_send)

    exc = RuntimeError("boom")
    setattr(exc, "_email_sent", True)
    exception_handler.handle_exception(RuntimeError, exc, None)


def test_setup_exception_logging_registers_handler(monkeypatch) -> None:
    exception_handler = _load_exception_handler(monkeypatch)

    added = {}

    real_get_logger = logging.getLogger

    class SpyLogger:
        def __init__(self, logger):
            self._logger = logger

        def addHandler(self, handler):
            added["handler"] = handler
            self._logger.addHandler(handler)

        def removeHandler(self, handler):
            return self._logger.removeHandler(handler)

        def setLevel(self, level):
            return self._logger.setLevel(level)

        def __getattr__(self, name):
            return getattr(self._logger, name)

    monkeypatch.setattr(
        exception_handler.logging, "getLogger", lambda: SpyLogger(real_get_logger())
    )

    exception_handler.setup_exception_logging()

    assert exception_handler.sys.excepthook is exception_handler.handle_exception
    assert isinstance(added["handler"], exception_handler.EmailExceptionHandler)
    assert added["handler"].level == logging.ERROR
