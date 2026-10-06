"""Transform the raw CoinGecko response into a tabular DataFrame
One row per (coin, vs_currency) combination, ready to validate and load into PostgreSQL
"""

from __future__ import annotations

import logging
from datetime import datetime

import pandas as pd

from crypto_pipeline.config import Settings

logger = logging.getLogger(__name__)

COLUMNS = [
    "coin_id",
    "symbol",
    "currency",
    "price",
    "market_cap",
    "volume_24h",
    "change_24h_pct",
    "collected_at",
]


def raw_json_to_dataframe(
    raw_data: dict,
    settings: Settings,
    collected_at: datetime,
) -> pd.DataFrame:
    """Flatten the CoinGecko JSON to one row per (coin_id, currency).
    `collected_at` is passed as a parameter (instead of using datetime.now()
    here) so that ALL rows from the same pipeline run share exactly the same timestamp. 
    This is what allows the UNIQUE constraint (coin_id, currency, collected_at)
    in the database to serve as real protection against duplicates.
    """

    rows: list[dict] = []

    for coin_id, values in raw_data.items():
        symbol = settings.coin_symbols.get(coin_id, coin_id.upper()[:10])

        for currency in settings.vs_currencies:
            price = values.get(currency)
            if price is None:
                logger.warning(
                    "Without price for %s in %s, skipping that row", coin_id, currency
                )
                continue

            rows.append(
                {
                    "coin_id": coin_id,
                    "symbol": symbol,
                    "currency": currency,
                    "price": price,
                    "market_cap": values.get(f"{currency}_market_cap"),
                    "volume_24h": values.get(f"{currency}_24h_vol"),
                    "change_24h_pct": values.get(f"{currency}_24h_change"),
                    "collected_at": collected_at,
                }
            )

    df = pd.DataFrame(rows, columns=COLUMNS)
    logger.info("Transformation completed: %d rows generated.", len(df))
    return df
