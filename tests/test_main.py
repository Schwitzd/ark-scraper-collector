import importlib
import runpy
import sys
import types


def _load_main(monkeypatch, extra_env=None):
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
    import ark_scraper_collector.main as main

    importlib.reload(config)
    importlib.reload(main)
    return main


def test_main_publishes_trades(monkeypatch) -> None:
    main = _load_main(monkeypatch)

    calls = {}

    def fake_setup():
        calls["setup"] = True

    def fake_download(url):
        calls["download_url"] = url
        return "/tmp/ARK_Trades.xls"

    def fake_parse(path):
        calls["parse_path"] = path
        return "2024-01-02", [{"ticker": "TSLA"}]

    async def fake_publish(trades, trade_date):
        calls["publish"] = (trades, trade_date)

    def fake_run(coro):
        calls["run"] = True
        try:
            coro.send(None)
        except StopIteration:
            return None

    monkeypatch.setattr(main, "setup_exception_logging", fake_setup)
    monkeypatch.setattr(main, "download_ark_file", fake_download)
    monkeypatch.setattr(main, "parse_trades", fake_parse)
    monkeypatch.setattr(main, "publish_trades", fake_publish)
    monkeypatch.setattr(main.asyncio, "run", fake_run)

    main.main()

    assert calls["setup"] is True
    assert calls["download_url"] == "https://example.com/file.xls"
    assert calls["parse_path"] == "/tmp/ARK_Trades.xls"
    assert calls["publish"] == ([{"ticker": "TSLA"}], "2024-01-02")
    assert calls["run"] is True


def test_main_logs_error_when_no_trades(monkeypatch, caplog) -> None:
    main = _load_main(monkeypatch)

    monkeypatch.setattr(main, "setup_exception_logging", lambda: None)
    monkeypatch.setattr(main, "download_ark_file", lambda *_: "/tmp/ARK_Trades.xls")
    monkeypatch.setattr(main, "parse_trades", lambda *_: (None, None))
    monkeypatch.setattr(main.asyncio, "run", lambda *_: None)

    with caplog.at_level("ERROR"):
        main.main()

    assert "Failed to extract trades." in caplog.text


def test_main_skips_publish_when_trades_empty(monkeypatch, caplog) -> None:
    main = _load_main(monkeypatch)

    monkeypatch.setattr(main, "setup_exception_logging", lambda: None)
    monkeypatch.setattr(main, "download_ark_file", lambda *_: "/tmp/ARK_Trades.xls")
    monkeypatch.setattr(main, "parse_trades", lambda *_: ("2024-01-02", []))

    def fail_publish(*_args, **_kwargs):
        raise AssertionError("publish_trades should not be called")

    monkeypatch.setattr(main, "publish_trades", fail_publish)
    monkeypatch.setattr(main.asyncio, "run", lambda *_: None)

    with caplog.at_level("ERROR"):
        main.main()

    assert "Failed to extract trades." in caplog.text


def test_main_module_invokes_main(monkeypatch) -> None:
    flags = {}

    sys.modules.pop("ark_scraper_collector.main", None)

    fake_config = types.ModuleType("ark_scraper_collector.config")

    class DummySettings:
        ARK_TRADE_FILE_URL = "https://example.com/file.xls"

    fake_config.SETTINGS = DummySettings()
    monkeypatch.setitem(sys.modules, "ark_scraper_collector.config", fake_config)

    fake_exception_handler = types.ModuleType(
        "ark_scraper_collector.logger.exception_handler"
    )

    def fake_setup_exception_logging() -> None:
        flags["setup"] = True

    fake_exception_handler.setup_exception_logging = fake_setup_exception_logging
    monkeypatch.setitem(
        sys.modules,
        "ark_scraper_collector.logger.exception_handler",
        fake_exception_handler,
    )

    fake_downloader = types.ModuleType("ark_scraper_collector.scraper.downloader")

    def fake_download_ark_file(url: str) -> str:
        flags["download"] = url
        return "/tmp/ARK_Trades.xls"

    fake_downloader.download_ark_file = fake_download_ark_file
    monkeypatch.setitem(
        sys.modules, "ark_scraper_collector.scraper.downloader", fake_downloader
    )

    fake_parser = types.ModuleType("ark_scraper_collector.scraper.parser")

    def fake_parse_trades(path: str):
        flags["parse"] = path
        return "2024-01-02", [{"ticker": "TSLA"}]

    fake_parser.parse_trades = fake_parse_trades
    monkeypatch.setitem(sys.modules, "ark_scraper_collector.scraper.parser", fake_parser)

    fake_publisher = types.ModuleType("ark_scraper_collector.mq.publisher")

    async def fake_publish_trades(trades, trade_date):
        flags["publish"] = (trades, trade_date)

    fake_publisher.publish_trades = fake_publish_trades
    monkeypatch.setitem(sys.modules, "ark_scraper_collector.mq.publisher", fake_publisher)

    runpy.run_module("ark_scraper_collector.main", run_name="__main__")

    assert flags["setup"] is True
    assert flags["download"] == "https://example.com/file.xls"
    assert flags["parse"] == "/tmp/ARK_Trades.xls"
    assert flags["publish"] == ([{"ticker": "TSLA"}], "2024-01-02")
