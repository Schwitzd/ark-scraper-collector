import pandas as pd

from ark_scraper_collector.scraper.parser import parse_trades


def test_parse_trades_extracts_rows(monkeypatch) -> None:
    df = pd.DataFrame(
        [
            ["junk", "", "", "", "", "", "", ""],
            ["FUND", "TRADE_DATE", "DIRECTION", "TICKER", "ISIN", "NAME", "SHARES", "%ETF"],
            ["ARKK", "2024-01-02", "Buy", "TSLA", "US88160R1014", "Tesla", 10, 0.1],
        ]
    )

    monkeypatch.setattr("ark_scraper_collector.scraper.parser.xlrd.open_workbook", lambda *a, **k: object())
    monkeypatch.setattr("ark_scraper_collector.scraper.parser.pd.read_excel", lambda *a, **k: df)

    trade_date, trades = parse_trades("fake.xls")

    assert trade_date == "2024-01-02"
    assert trades is not None
    assert len(trades) == 1
    assert trades[0]["ticker"] == "TSLA"
    assert "isin" not in trades[0]


def test_parse_trades_missing_header_returns_none(monkeypatch) -> None:
    df = pd.DataFrame([["nope", "", "", "", "", "", "", ""]])

    monkeypatch.setattr("ark_scraper_collector.scraper.parser.xlrd.open_workbook", lambda *a, **k: object())
    monkeypatch.setattr("ark_scraper_collector.scraper.parser.pd.read_excel", lambda *a, **k: df)

    trade_date, trades = parse_trades("fake.xls")

    assert trade_date is None
    assert trades is None


def test_parse_trades_drops_blank_rows_and_uses_min_trade_date(monkeypatch) -> None:
    df = pd.DataFrame(
        [
            ["junk", "", "", "", "", "", "", ""],
            ["FUND", "TRADE_DATE", "DIRECTION", "TICKER", "ISIN", "NAME", "SHARES", "%ETF"],
            ["ARKK", "2024-01-03", "Buy", "TSLA", "US88160R1014", "Tesla", 10, 0.1],
            [None, None, None, None, None, None, None, None],
            ["ARKK", "2024-01-02", "Sell", "NVDA", "US67066G1040", "Nvidia", 5, 0.2],
        ]
    )

    monkeypatch.setattr("ark_scraper_collector.scraper.parser.xlrd.open_workbook", lambda *a, **k: object())
    monkeypatch.setattr("ark_scraper_collector.scraper.parser.pd.read_excel", lambda *a, **k: df)

    trade_date, trades = parse_trades("fake.xls")

    assert trade_date == "2024-01-02"
    assert trades is not None
    assert len(trades) == 2
    assert {trade["ticker"] for trade in trades} == {"TSLA", "NVDA"}
