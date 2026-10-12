"""Upload the validated data to PostgreSQL (Neon/Supabase in the cloud)
Uses explicit SQL with ON CONFLICT instead of `DataFrame.to_sql()` to
have fine control over duplicate prevention, which is a project requirement
"""

from __future__ import annotations

import logging
from datetime import date, datetime

import pandas as pd
from sqlalchemy import Engine, create_engine, text

from crypto_pipeline.config import Settings

logger = logging.getLogger(__name__)

_INSERT_SNAPSHOT_SQL = text(
    """
    INSERT INTO crypto_market_snapshot
        (coin_id, symbol, currency, price, market_cap, volume_24h,
         change_24h_pct, collected_at)
    VALUES
        (:coin_id, :symbol, :currency, :price, :market_cap, :volume_24h,
         :change_24h_pct, :collected_at)
    ON CONFLICT ON CONSTRAINT uq_crypto_snapshot DO NOTHING
    """
)

_UPSERT_SUMMARY_SQL = text(
    """
    INSERT INTO crypto_market_summary
        (summary_date, period_start, period_end, summary_text, model_name)
    VALUES
        (:summary_date, :period_start, :period_end, :summary_text, :model_name)
    ON CONFLICT ON CONSTRAINT uq_market_summary_date DO UPDATE SET
        period_start = EXCLUDED.period_start,
        period_end = EXCLUDED.period_end,
        summary_text = EXCLUDED.summary_text,
        model_name = EXCLUDED.model_name,
        created_at = NOW()
    """
)


def get_engine(settings: Settings) -> Engine:
    # pool_pre_ping avoids errors from "idle" connections that many
    # free Postgres providers (Supabase) close after a while of inactivity
    return create_engine(settings.database_url, pool_pre_ping=True)


def load_snapshot(df: pd.DataFrame, engine: Engine) -> int:
    """Uploads each row; duplicate rows are silently ignored."""
    records = df.to_dict(orient="records")

    with engine.begin() as conn:
        for record in records:
            conn.execute(_INSERT_SNAPSHOT_SQL, record)

    logger.info("Upload completed: %d rows processed towards crypto_market_snapshot.", len(records))
    return len(records)


def load_summary(
    engine: Engine,
    summary_date: date,
    period_start: datetime,
    period_end: datetime,
    summary_text: str,
    model_name: str,
) -> None:
    with engine.begin() as conn:
        conn.execute(
            _UPSERT_SUMMARY_SQL,
            {
                "summary_date": summary_date,
                "period_start": period_start,
                "period_end": period_end,
                "summary_text": summary_text,
                "model_name": model_name,
            },
        )
    logger.info("Summary saved in crypto_market_summary for %s.", summary_date)
