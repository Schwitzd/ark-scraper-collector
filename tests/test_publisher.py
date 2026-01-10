import asyncio
import importlib
import json
import logging

import pytest


def _load_publisher(monkeypatch, extra_env=None):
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
    import ark_scraper_collector.mq.publisher as publisher

    importlib.reload(config)
    importlib.reload(publisher)
    return publisher


def test_publish_trades_sends_messages_and_closes_connection(monkeypatch) -> None:
    publisher = _load_publisher(monkeypatch)

    captured = {
        "url": None,
        "bound": None,
        "published": [],
        "closed": False,
    }

    class DummyMessage:
        def __init__(self, body, content_type, delivery_mode):
            self.body = body
            self.content_type = content_type
            self.delivery_mode = delivery_mode

    class DummyExchange:
        async def publish(self, message, routing_key):
            captured["published"].append((message, routing_key))

    class DummyQueue:
        async def bind(self, exchange, routing_key):
            captured["bound"] = (exchange, routing_key)

    class DummyChannel:
        async def declare_exchange(self, name, exchange_type, durable):
            captured["exchange_name"] = name
            captured["exchange_type"] = exchange_type
            captured["exchange_durable"] = durable
            return DummyExchange()

        async def declare_queue(self, name, durable=None, passive=None, **_kwargs):
            captured["queue_name"] = name
            captured["queue_durable"] = durable
            captured["queue_passive"] = passive
            return DummyQueue()

    class DummyConnection:
        async def channel(self, *args, **kwargs):
            return DummyChannel()

        async def close(self):
            captured["closed"] = True

    async def fake_connect_robust(url):
        captured["url"] = url
        return DummyConnection()

    monkeypatch.setattr(publisher.aio_pika, "connect_robust", fake_connect_robust)
    monkeypatch.setattr(publisher, "Message", DummyMessage)

    trades = [{"ticker": "TSLA"}, {"ticker": "NVDA"}]
    asyncio.run(publisher.publish_trades(trades, "2024-01-02"))

    assert captured["url"] == "amqp://guest:guest@localhost/"
    assert captured["bound"][1] == "ark.trades"
    assert len(captured["published"]) == 2
    assert captured["closed"] is True

    payload = json.loads(captured["published"][0][0].body.decode("utf-8"))
    assert payload["trade_date"] == "2024-01-02"
    assert payload["trade"] == {"ticker": "TSLA"}


def test_publish_trades_applies_vhost_from_env(monkeypatch) -> None:
    publisher = _load_publisher(
        monkeypatch,
        extra_env={"RABBITMQ_VHOST": "ark.vhost"},
    )

    captured = {"url": None}

    class DummyExchange:
        async def publish(self, message, routing_key):
            return None

    class DummyQueue:
        async def bind(self, exchange, routing_key):
            return None

    class DummyChannel:
        async def declare_exchange(self, name, exchange_type, durable):
            return DummyExchange()

        async def declare_queue(self, name, durable=None, passive=None, **_kwargs):
            return DummyQueue()

    class DummyConnection:
        async def channel(self, *args, **kwargs):
            return DummyChannel()

        async def close(self):
            return None

    async def fake_connect_robust(url):
        captured["url"] = url
        return DummyConnection()

    monkeypatch.setattr(publisher.aio_pika, "connect_robust", fake_connect_robust)

    asyncio.run(publisher.publish_trades([], "2024-01-02"))

    assert captured["url"] == "amqp://guest:guest@localhost/ark.vhost"


def test_publish_trades_ignores_vhost_when_url_includes_path(
    monkeypatch,
    caplog,
) -> None:
    publisher = _load_publisher(
        monkeypatch,
        extra_env={
            "RABBITMQ_URL": "amqp://guest:guest@localhost/existing",
            "RABBITMQ_VHOST": "ignored",
        },
    )

    captured = {"url": None}

    class DummyExchange:
        async def publish(self, message, routing_key):
            return None

    class DummyQueue:
        async def bind(self, exchange, routing_key):
            return None

    class DummyChannel:
        async def declare_exchange(self, name, exchange_type, durable):
            return DummyExchange()

        async def declare_queue(self, name, durable=None, passive=None, **_kwargs):
            return DummyQueue()

    class DummyConnection:
        async def channel(self, *args, **kwargs):
            return DummyChannel()

        async def close(self):
            return None

    async def fake_connect_robust(url):
        captured["url"] = url
        return DummyConnection()

    monkeypatch.setattr(publisher.aio_pika, "connect_robust", fake_connect_robust)

    with caplog.at_level(logging.WARNING):
        asyncio.run(publisher.publish_trades([], "2024-01-02"))

    assert captured["url"] == "amqp://guest:guest@localhost/existing"
    assert "RABBITMQ_URL already includes a vhost" in caplog.text


def test_publish_trades_applies_username_password(monkeypatch) -> None:
    publisher = _load_publisher(
        monkeypatch,
        extra_env={
            "RABBITMQ_URL": "amqp://localhost/",
            "RABBITMQ_USERNAME": "user",
            "RABBITMQ_PASSWORD": "secret",
        },
    )

    captured = {"url": None}

    class DummyExchange:
        async def publish(self, message, routing_key):
            return None

    class DummyQueue:
        async def bind(self, exchange, routing_key):
            return None

    class DummyChannel:
        async def declare_exchange(self, name, exchange_type, durable):
            return DummyExchange()

        async def declare_queue(self, name, durable=None, passive=None, **_kwargs):
            return DummyQueue()

    class DummyConnection:
        async def channel(self, *args, **kwargs):
            return DummyChannel()

        async def close(self):
            return None

    async def fake_connect_robust(url):
        captured["url"] = url
        return DummyConnection()

    monkeypatch.setattr(publisher.aio_pika, "connect_robust", fake_connect_robust)

    asyncio.run(publisher.publish_trades([], "2024-01-02"))

    assert captured["url"] == "amqp://user:secret@localhost/"


def test_publish_trades_ignores_username_password_when_url_has_credentials(
    monkeypatch,
    caplog,
) -> None:
    publisher = _load_publisher(
        monkeypatch,
        extra_env={
            "RABBITMQ_URL": "amqp://guest:guest@localhost/",
            "RABBITMQ_USERNAME": "user",
            "RABBITMQ_PASSWORD": "secret",
        },
    )

    captured = {"url": None}

    class DummyExchange:
        async def publish(self, message, routing_key):
            return None

    class DummyQueue:
        async def bind(self, exchange, routing_key):
            return None

    class DummyChannel:
        async def declare_exchange(self, name, exchange_type, durable):
            return DummyExchange()

        async def declare_queue(self, name, durable=None, passive=None, **_kwargs):
            return DummyQueue()

    class DummyConnection:
        async def channel(self, *args, **kwargs):
            return DummyChannel()

        async def close(self):
            return None

    async def fake_connect_robust(url):
        captured["url"] = url
        return DummyConnection()

    monkeypatch.setattr(publisher.aio_pika, "connect_robust", fake_connect_robust)

    with caplog.at_level(logging.WARNING):
        asyncio.run(publisher.publish_trades([], "2024-01-02"))

    assert captured["url"] == "amqp://guest:guest@localhost/"
    assert "RABBITMQ_URL already includes credentials" in caplog.text


def test_publish_trades_logs_and_reraises_on_connect_failure(
    monkeypatch,
    caplog,
) -> None:
    publisher = _load_publisher(monkeypatch)

    async def fake_connect_robust(url):
        raise RuntimeError("no broker")

    monkeypatch.setattr(publisher.aio_pika, "connect_robust", fake_connect_robust)

    with caplog.at_level(logging.ERROR):
        try:
            asyncio.run(publisher.publish_trades([], "2024-01-02"))
        except RuntimeError as exc:
            assert "no broker" in str(exc)
        else:
            raise AssertionError("Expected RuntimeError to be raised.")

    assert "Failed to publish trades to RabbitMQ" in caplog.text


def test_publish_trades_logs_auth_failure(monkeypatch, caplog) -> None:
    publisher = _load_publisher(
        monkeypatch,
        extra_env={
            "RABBITMQ_URL": "amqp://user:secret@localhost/",
        },
    )

    class DummyAuthError(Exception):
        pass

    async def fake_connect_robust(url):
        raise DummyAuthError("bad creds")

    monkeypatch.setattr(
        publisher.aio_pika.exceptions,
        "ProbableAuthenticationError",
        DummyAuthError,
        raising=False,
    )
    monkeypatch.setattr(publisher.aio_pika, "connect_robust", fake_connect_robust)

    with caplog.at_level(logging.ERROR):
        try:
            asyncio.run(publisher.publish_trades([], "2024-01-02"))
        except DummyAuthError:
            pass
        else:
            raise AssertionError("Expected DummyAuthError to be raised.")

    assert "RabbitMQ authentication failed for amqp://user:********@localhost/" in caplog.text


def test_publish_trades_closes_connection_on_publish_failure(
    monkeypatch,
    caplog,
) -> None:
    publisher = _load_publisher(monkeypatch)

    captured = {"closed": False}

    class DummyExchange:
        async def publish(self, message, routing_key):
            raise RuntimeError("publish failed")

    class DummyQueue:
        async def bind(self, exchange, routing_key):
            return None

    class DummyChannel:
        async def declare_exchange(self, name, exchange_type, durable):
            return DummyExchange()

        async def declare_queue(self, name, durable=None, passive=None, **_kwargs):
            return DummyQueue()

    class DummyConnection:
        async def channel(self, *args, **kwargs):
            return DummyChannel()

        async def close(self):
            captured["closed"] = True

    async def fake_connect_robust(url):
        return DummyConnection()

    monkeypatch.setattr(publisher.aio_pika, "connect_robust", fake_connect_robust)

    with caplog.at_level(logging.ERROR):
        with pytest.raises(RuntimeError, match="publish failed"):
            asyncio.run(publisher.publish_trades([{"ticker": "TSLA"}], "2024-01-02"))

    assert captured["closed"] is True
    assert "Failed to publish trades to RabbitMQ" in caplog.text
