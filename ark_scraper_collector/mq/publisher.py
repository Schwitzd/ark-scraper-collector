import json
import logging
from typing import Dict, List, Optional

import aio_pika
from aio_pika import DeliveryMode, ExchangeType, Message
from aio_pika import exceptions as aio_pika_exceptions
from yarl import URL

from ark_scraper_collector.config import SETTINGS
from ark_scraper_collector.utils.redaction import redact_text


def _resolve_rabbitmq_url(
    base_url: str,
    vhost: Optional[str],
    username: Optional[str],
    password: Optional[str],
) -> tuple[str, bool, bool]:
    vhost_ignored = False
    creds_ignored = False
    parsed = URL(base_url)

    if username or password:
        if parsed.user is not None or parsed.password is not None:
            creds_ignored = True
        else:
            parsed = parsed.with_user(username or "").with_password(password or "")

    if not vhost or vhost == "/":
        return str(parsed), vhost_ignored, creds_ignored

    if parsed.path not in ("", "/"):
        vhost_ignored = True
        return str(parsed), vhost_ignored, creds_ignored

    normalized_vhost = vhost.lstrip("/")
    return str(parsed.with_path(f"/{normalized_vhost}")), vhost_ignored, creds_ignored


async def publish_trades(trades: List[Dict], trade_date: str) -> None:
    """Publish parsed trades to RabbitMQ as JSON messages."""
    connection = None
    resolved_url, vhost_ignored, creds_ignored = _resolve_rabbitmq_url(
        SETTINGS.RABBITMQ_URL,
        SETTINGS.RABBITMQ_VHOST,
        SETTINGS.RABBITMQ_USERNAME,
        SETTINGS.RABBITMQ_PASSWORD,
    )
    redacted_url = redact_text(resolved_url)
    auth_error_type = getattr(
        aio_pika_exceptions,
        "ProbableAuthenticationError",
        None,
    )
    try:
        if creds_ignored:
            logging.warning(
                "RABBITMQ_URL already includes credentials; ignoring RABBITMQ_USERNAME/RABBITMQ_PASSWORD.",
            )
        if vhost_ignored:
            logging.warning(
                "RABBITMQ_URL already includes a vhost; ignoring RABBITMQ_VHOST.",
            )
        logging.info("Connecting to RabbitMQ at %s", redacted_url)
        connection = await aio_pika.connect_robust(resolved_url)
        logging.info("Connected to RabbitMQ at %s", redacted_url)
        channel = await connection.channel(publisher_confirms=True)
        exchange = await channel.declare_exchange(
            SETTINGS.RABBITMQ_EXCHANGE,
            ExchangeType.TOPIC,
            durable=True,
        )
        queue = await channel.declare_queue(
            SETTINGS.RABBITMQ_QUEUE,
            durable=True,
            passive=True,
        )
        await queue.bind(exchange, routing_key=SETTINGS.RABBITMQ_ROUTING_KEY)

        for trade in trades:
            payload = {
                "trade_date": trade_date,
                "trade": trade,
            }
            body = json.dumps(payload, default=str).encode("utf-8")
            message = Message(
                body=body,
                content_type="application/json",
                delivery_mode=DeliveryMode.PERSISTENT,
            )
            await exchange.publish(
                message,
                routing_key=SETTINGS.RABBITMQ_ROUTING_KEY,
            )

        logging.info(
            "Published %d trades to RabbitMQ for date %s.",
            len(trades),
            trade_date,
        )
    except Exception as exc:
        if auth_error_type and isinstance(exc, auth_error_type):
            logging.error(
                "RabbitMQ authentication failed for %s. Check username/password and "
                "vhost permissions.",
                redacted_url,
                exc_info=True,
            )
        else:
            logging.error(
                "Failed to publish trades to RabbitMQ at %s: %s",
                redacted_url,
                exc,
            )
        raise
    finally:
        if connection is not None:
            await connection.close()
