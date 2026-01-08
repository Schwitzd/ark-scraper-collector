import importlib


def test_no_traceback_formatter_suppresses_exception_text(monkeypatch) -> None:
    required_env = {
        "ARK_TRADE_FILE_URL": "https://example.com/file.xls",
        "RABBITMQ_URL": "amqp://guest:guest@localhost/",
        "RABBITMQ_EXCHANGE": "ark.trades",
        "RABBITMQ_QUEUE": "ark.trades",
        "RABBITMQ_ROUTING_KEY": "ark.trades",
    }
    for key, value in required_env.items():
        monkeypatch.setenv(key, value)

    import ark_scraper_collector.config as config

    importlib.reload(config)
    formatter = config._NoTracebackFormatter()
    assert formatter.formatException((ValueError, ValueError("boom"), None)) == ""
