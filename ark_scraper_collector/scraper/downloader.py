import logging
import os
import requests


def download_ark_file(url: str) -> str:
    """Download the Excel file from the provided URL and save it locally."""
    file_path = "/tmp/ARK_Trades.xls"
    expected_content_types = {
        "application/vnd.ms-excel",
        "application/octet-stream",
    }

    logging.info("Starting download of ARK trades file from: %s", url)

    try:
        response: requests.Response = requests.get(url, timeout=10)
        response.raise_for_status()
        content_type = (
            response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        )
        if content_type and content_type not in expected_content_types:
            raise RuntimeError(f"Unexpected content type: {content_type}")

        logging.info(
            "Successfully downloaded the file. Size: %d bytes", len(response.content)
        )

        # Ensure the directory exists before saving the file
        os.makedirs(os.path.dirname(file_path), exist_ok=True)

        with open(file_path, "wb") as f:
            f.write(response.content)

        logging.info("File saved successfully: %s", file_path)
        return file_path
    except requests.Timeout as e:
        logging.error("Download request timed out: %s", e)
        raise RuntimeError("Download request timed out") from e
    except requests.RequestException as e:
        logging.error("Failed to download the file: %s", e)
        raise RuntimeError(f"Failed to download the file: {e}") from e
    except Exception as e:
        logging.error("An error occurred while saving the file: %s", e)
        raise RuntimeError(f"An error occurred while saving the file: {e}") from e
