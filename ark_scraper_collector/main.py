import asyncio
import logging
from ark_scraper_collector.mq.publisher import publish_trades
from ark_scraper_collector.scraper.downloader import download_ark_file
from ark_scraper_collector.scraper.parser import parse_trades
from ark_scraper_collector.logger.exception_handler import setup_exception_logging
from ark_scraper_collector.config import SETTINGS


def main() -> None:
    # Initialize global exception handling
    setup_exception_logging()

    logging.info("Starting Ark Scraper process...")

    # Download ARK trades file
    ark_file = download_ark_file(SETTINGS.ARK_TRADE_FILE_URL)

    # Parse trades and extract trade_date
    trade_date, trades = parse_trades(ark_file)

    if trade_date and trades:
        logging.info("Trade date extracted: %s", trade_date)
        asyncio.run(publish_trades(trades, trade_date))
    else:
        logging.error("Failed to extract trades.", exc_info=True)


if __name__ == "__main__":
    main()
