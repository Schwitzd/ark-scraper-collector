import logging
import sys
import traceback
from typing import Any, Optional, Type

import requests

from ark_scraper_collector.config import SETTINGS
from ark_scraper_collector.utils.redaction import redact_text

SUBJECT: str = "Ark Scraper Collector - Exception Alert"


def send_exception_email(
    exc_type: Type[BaseException],
    exc_value: BaseException,
    exc_traceback: Optional[Any],
) -> None:
    """Send an email via REST API with exception details."""
    if not SETTINGS.TO_EMAILS or not SETTINGS.MAILER_API_URL:
        return

    if SETTINGS.MAILER_INCLUDE_TRACEBACK:
        error_message = "".join(
            traceback.format_exception(exc_type, exc_value, exc_traceback)
        )
    else:
        error_message = f"{exc_type.__name__}: {exc_value}"
    error_message = redact_text(error_message)

    payload: dict[str, Any] = {
        "to": SETTINGS.TO_EMAILS,
        "subject": SUBJECT,
        "body": f"An exception occurred:\n\n{error_message}",
    }

    headers: dict[str, str] = {"Content-Type": "application/json"}
    if SETTINGS.MAILER_API_KEY:
        headers["Authorization"] = f"Bearer {SETTINGS.MAILER_API_KEY}"

    try:
        response = requests.post(
            SETTINGS.MAILER_API_URL,
            json=payload,
            headers=headers,
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException as e:
        logging.error("Failed to send exception email: %s", redact_text(str(e)))


def handle_exception(
    exc_type: Type[BaseException],
    exc_value: BaseException,
    exc_traceback: Optional[Any],
) -> None:
    """Handles uncaught exceptions (sys.excepthook)."""
    if getattr(exc_value, "_email_sent", False):
        return
    send_exception_email(exc_type, exc_value, exc_traceback)


class EmailExceptionHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        if record.exc_info:
            exc_type, exc_value, exc_traceback = record.exc_info
            if exc_type is not None and exc_value is not None:
                setattr(exc_value, "_email_sent", True)
                send_exception_email(exc_type, exc_value, exc_traceback)


def setup_exception_logging() -> None:
    """Attach the global exception handler and intercept logging.error."""

    # Set sys.excepthook for uncaught exceptions
    sys.excepthook = handle_exception

    # Send emails for logged exceptions without overriding logging behavior
    handler = EmailExceptionHandler()
    handler.setLevel(logging.ERROR)
    logging.getLogger().addHandler(handler)
