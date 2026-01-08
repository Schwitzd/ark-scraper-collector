from ark_scraper_collector.utils.redaction import redact_text


def test_redact_text_scrubs_urls_and_tokens() -> None:
    text = "amqp://user:secret@host/ token=abc api_key=def Bearer xyz"
    redacted = redact_text(text)

    assert "amqp://user:********@host/" in redacted
    assert "token=********" in redacted
    assert "api_key=********" in redacted
    assert "Bearer ********" in redacted
