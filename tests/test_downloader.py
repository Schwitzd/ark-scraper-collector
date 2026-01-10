import io

import pytest
import requests

from ark_scraper_collector.scraper.downloader import download_ark_file


class DummyResponse:
    def __init__(self, headers: dict[str, str], content: bytes) -> None:
        self.headers = headers
        self.content = content

    def raise_for_status(self) -> None:
        return None


class DummyFile(io.BytesIO):
    def __enter__(self) -> "DummyFile":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


class CaptureFile(io.BytesIO):
    def __enter__(self) -> "CaptureFile":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


def test_download_rejects_unexpected_content_type(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(url: str, timeout: int) -> DummyResponse:
        return DummyResponse({"Content-Type": "text/html"}, b"not a spreadsheet")

    monkeypatch.setattr(
        "ark_scraper_collector.scraper.downloader.requests.get",
        fake_get,
    )

    with pytest.raises(RuntimeError, match="Unexpected content type"):
        download_ark_file("https://example.com/file.xls")


def test_download_returns_path(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(url: str, timeout: int) -> DummyResponse:
        return DummyResponse({"Content-Type": "application/vnd.ms-excel"}, b"data")

    monkeypatch.setattr(
        "ark_scraper_collector.scraper.downloader.requests.get",
        fake_get,
    )
    monkeypatch.setattr("ark_scraper_collector.scraper.downloader.os.makedirs", lambda *a, **k: None)
    monkeypatch.setattr("builtins.open", lambda *a, **k: DummyFile())

    file_path = download_ark_file("https://example.com/file.xls")
    assert file_path == "/tmp/ARK_Trades.xls"


def test_download_raises_on_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(url: str, timeout: int) -> DummyResponse:
        raise requests.Timeout("slow")

    monkeypatch.setattr(
        "ark_scraper_collector.scraper.downloader.requests.get",
        fake_get,
    )

    with pytest.raises(RuntimeError, match="Download request timed out"):
        download_ark_file("https://example.com/file.xls")


def test_download_raises_on_request_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(url: str, timeout: int) -> DummyResponse:
        raise requests.RequestException("boom")

    monkeypatch.setattr(
        "ark_scraper_collector.scraper.downloader.requests.get",
        fake_get,
    )

    with pytest.raises(RuntimeError, match="Failed to download the file: boom"):
        download_ark_file("https://example.com/file.xls")


def test_download_writes_response_body(monkeypatch: pytest.MonkeyPatch) -> None:
    content = b"spreadsheet-bytes"
    capture = CaptureFile()

    def fake_get(url: str, timeout: int) -> DummyResponse:
        return DummyResponse({"Content-Type": "application/vnd.ms-excel"}, content)

    monkeypatch.setattr(
        "ark_scraper_collector.scraper.downloader.requests.get",
        fake_get,
    )
    monkeypatch.setattr("ark_scraper_collector.scraper.downloader.os.makedirs", lambda *a, **k: None)
    monkeypatch.setattr("builtins.open", lambda *a, **k: capture)

    download_ark_file("https://example.com/file.xls")

    assert capture.getvalue() == content
