import logging
import sys
from typing import Any, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class _NoTracebackFormatter(logging.Formatter):
    def formatException(self, ei) -> str:
        return ""


class Settings(BaseSettings):
    ARK_TRADE_FILE_URL: str
    TO_EMAILS: Optional[str] = None
    MAILER_API_URL: Optional[str] = None
    MAILER_API_KEY: Optional[str] = None
    MAILER_INCLUDE_TRACEBACK: bool = False
    RABBITMQ_URL: str
    RABBITMQ_VHOST: Optional[str] = None
    RABBITMQ_USERNAME: Optional[str] = None
    RABBITMQ_PASSWORD: Optional[str] = None
    RABBITMQ_EXCHANGE: str
    RABBITMQ_QUEUE: str
    RABBITMQ_ROUTING_KEY: str

    model_config = SettingsConfigDict(extra="ignore")

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


SETTINGS = Settings()

_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(
    _NoTracebackFormatter("%(asctime)s - %(levelname)s - %(message)s")
)
logging.basicConfig(level=logging.INFO, handlers=[_handler])
