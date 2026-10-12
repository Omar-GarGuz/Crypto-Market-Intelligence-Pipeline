from datetime import datetime, timezone

import pandas as pd
import pytest

from crypto_pipeline.validate import ValidationError, validate_snapshot


def _valid_row(**overrides) -> dict:
    row = {
        "coin_id": "bitcoin",
        "symbol": "BTC",
        "currency": "usd",
        "price": 68000.5,
        "market_cap": 1_300_000_000_000.0,
        "volume_24h": 25_000_000_000.0,
        "change_24h_pct": 1.5,
        "collected_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
    }
    row.update(overrides)
    return row


def test_validate_snapshot_accepts_valid_data():
    df = pd.DataFrame([_valid_row(), _valid_row(coin_id="ethereum", symbol="ETH")])
    validated = validate_snapshot(df)
    assert len(validated) == 2


def test_validate_snapshot_rejects_negative_price():
    df = pd.DataFrame([_valid_row(price=-10.0)])
    with pytest.raises(ValidationError):
        validate_snapshot(df)


def test_validate_snapshot_rejects_empty_dataframe():
    df = pd.DataFrame(
        columns=[
            "coin_id",
            "symbol",
            "currency",
            "price",
            "market_cap",
            "volume_24h",
            "change_24h_pct",
            "collected_at",
        ]
    )
    with pytest.raises(ValidationError):
        validate_snapshot(df)


def test_validate_snapshot_allows_null_market_cap():
    df = pd.DataFrame([_valid_row(market_cap=None, volume_24h=None)])
    validated = validate_snapshot(df)
    assert validated.iloc[0]["market_cap"] is None or pd.isna(validated.iloc[0]["market_cap"])
