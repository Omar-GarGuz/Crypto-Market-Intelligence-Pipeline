"""Transform the raw CoinGecko response into a tabular DataFrame
One row per (coin_id, currency) combination, ready to validate and load into PostgreSQL.
The `collected_at` timestamp is used to ensure that all rows from the same
pipeline run share the same timestamp, allowing the UNIQUE constraint
(coin_id, currency, collected_at) in the database to serve as a real
protection against duplicates.

Extract data from the public CoinGecko API
Official documentation of the endpoint used:
https://docs.coingecko.com/reference/simple-price"""

from __future__ import annotations

import logging

import requests

from crypto_pipeline.config import Settings

logger = logging.getLogger(__name__)


class ExtractionError(RuntimeError):
    """Raised when the API does not respond correctly"""


def fetch_current_prices(settings: Settings) -> dict:
    """Calls the CoinGecko API and returns the raw JSON response.
    Example response for ids=bitcoin&vs_currencies=usd,cop:

        {
          "bitcoin": {
            "usd": 68000.12,
            "usd_market_cap": 1340000000000,
            "usd_24h_vol": 25000000000,
            "usd_24h_change": 1.23,
            "cop": 265000000.0,
            "cop_market_cap": ...,
            "cop_24h_vol": ...,
            "cop_24h_change": 1.23
          },
          "ethereum": {...},
          "solana": {...}
        }
    """
    url = f"{settings.coingecko_base_url}/simple/price"
    params = {
        "ids": ",".join(settings.coin_ids),
        "vs_currencies": ",".join(settings.vs_currencies),
        "include_market_cap": "true",
        "include_24hr_vol": "true",
        "include_24hr_change": "true",
    }
    headers = {}
    if settings.coingecko_api_key:
        # CoinGecko API uses this header for the free plan with a key
        headers["x-cg-demo-api-key"] = settings.coingecko_api_key

    logger.info(
        "Consultando CoinGecko: coins=%s currencies=%s", settings.coin_ids, settings.vs_currencies
    )

    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=settings.request_timeout_seconds,
        )
        response.raise_for_status()
    except requests.exceptions.Timeout as exc:
        raise ExtractionError(
            f"Coingecko did not respond within {settings.request_timeout_seconds}s"
        ) from exc
    except requests.exceptions.HTTPError as exc:
        raise ExtractionError(
            f"Coingecko returned an HTTP error: {exc.response.status_code} "
            f"— {exc.response.text[:200]}"
        ) from exc
    except requests.exceptions.RequestException as exc:
        raise ExtractionError(f"Request error calling CoinGecko: {exc}") from exc

    data = response.json()

    if not data:
        raise ExtractionError(
            "CoinGecko returned an empty response. Check the API status or the request parameters"
        )

    missing = [coin for coin in settings.coin_ids if coin not in data]
    if missing:
        logger.warning("CoinGecko did not return data for: %s", missing)

    logger.info("Response from CoinGecko received successfully (%d coins)", len(data))
    return data
