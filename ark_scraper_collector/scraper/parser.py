import logging
from typing import Optional

import pandas as pd
import xlrd
from xlrd.biffh import XLRDError


def parse_trades(
    file_name: str,
) -> tuple[Optional[str], Optional[list[dict[str, object]]]]:
    """Extract and transform the tickers table into a list of dictionaries for insertion,
    while also returning the first trade_date found in the dataset.
    """
    try:
        logging.info("Opening workbook: %s", file_name)
        workbook = xlrd.open_workbook(file_name, ignore_workbook_corruption=True)

        # Load the entire file without headers first
        df = pd.read_excel(workbook, engine="xlrd", header=None)

        # Find the header row where "FUND" appears
        header_row_index = None
        for i, row in enumerate(df.itertuples(index=False, name=None), start=0):
            if "FUND" in row:
                header_row_index = i
                break

        if header_row_index is None:
            logging.error("Could not find the header row containing 'FUND'.")
            raise ValueError("Could not find the header row containing 'FUND'.")

        logging.info("Header row detected at index: %d", header_row_index)

        # Slice rows after the header row
        df_table = df.iloc[header_row_index + 1 :].copy()

        # Ensure column names are correctly assigned
        df_table.columns = [
            "fund",
            "trade_date",
            "direction",
            "ticker",
            "isin",
            "name",
            "shares",
            "etf_percent",
        ]

        # Drop any rows with all NaN values (clean-up)
        df_table = df_table.dropna(how="all")

        # Convert trade_date column to proper format
        df_table["trade_date"] = pd.to_datetime(df_table["trade_date"]).dt.date

        # Extract the first unique trade date (assuming all rows have the same trade_date)
        trade_date_value = df_table["trade_date"].min() if not df_table.empty else None
        trade_date = (
            trade_date_value.isoformat() if trade_date_value is not None else None
        )

        # Drop columns that aren't needed for the database (`isin`)
        df_table.drop(columns=["isin"], inplace=True)

        # Convert DataFrame to a list of dictionaries
        trades = [
            {str(key): value for key, value in record.items()}
            for record in df_table.to_dict(orient="records")
        ]

        logging.info("Extracted %d trades ready for insertion", len(trades))

        return trade_date, trades
    except (ValueError, OSError, XLRDError, pd.errors.ParserError, TypeError) as e:
        logging.error("Error extracting trades: %s", e)
        return None, None
