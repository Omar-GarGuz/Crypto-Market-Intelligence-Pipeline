from datetime import datetime, timezone

from crypto_pipeline.config import Settings
from crypto_pipeline.transform import raw_json_to_dataframe


def make_settings() -> Settings:
    return Settings(
        app_env="test",
        log_level="INFO",
        timezone="UTC",
        database_url="postgresql+psycopg://user:pass@localhost/db",
        coingecko_base_url="https://api.coingecko.com/api/v3",
        coingecko_api_key=None,
        coin_ids=["bitcoin", "ethereum"],
        vs_currencies=["usd", "cop"],
        request_timeout_seconds=15,
        anthropic_api_key=None,
        anthropic_model="claude-haiku-4-5-20251001",
        gemini_api_key=None,
        gemini_model="gemini-2.5-flash-lite",
        groq_api_key=None,
        groq_model="openai/gpt-oss-20b",
        llm_provider="anthropic",
    )


def test_raw_json_to_dataframe_happy_path():
    settings = make_settings()
    collected_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    raw_data = {
        "bitcoin": {
            "usd": 68000.5,
            "usd_market_cap": 1_300_000_000_000,
            "usd_24h_vol": 25_000_000_000,
            "usd_24h_change": 1.5,
            "cop": 265_000_000.0,
            "cop_market_cap": 5_000_000_000_000,
            "cop_24h_vol": 100_000_000_000,
            "cop_24h_change": 1.5,
        },
        "ethereum": {
            "usd": 3400.2,
            "usd_market_cap": 400_000_000_000,
            "usd_24h_vol": 12_000_000_000,
            "usd_24h_change": -0.8,
            "cop": 13_200_000.0,
            "cop_market_cap": 1_500_000_000_000,
            "cop_24h_vol": 45_000_000_000,
            "cop_24h_change": -0.8,
        },
    }

    df = raw_json_to_dataframe(raw_data, settings, collected_at)

    # 2 monedas x 2 divisas = 4 filas
    assert len(df) == 4
    assert set(df["coin_id"]) == {"bitcoin", "ethereum"}
    assert set(df["currency"]) == {"usd", "cop"}
    assert (df["collected_at"] == collected_at).all()

    btc_usd = df[(df["coin_id"] == "bitcoin") & (df["currency"] == "usd")].iloc[0]
    assert btc_usd["symbol"] == "BTC"
    assert btc_usd["price"] == 68000.5
    assert btc_usd["change_24h_pct"] == 1.5


def test_raw_json_to_dataframe_skips_missing_currency():
    settings = make_settings()
    collected_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    # "cop" no viene en la respuesta para bitcoin (simula respuesta parcial)
    raw_data = {"bitcoin": {"usd": 68000.5}}

    df = raw_json_to_dataframe(raw_data, settings, collected_at)

    assert len(df) == 1
    assert df.iloc[0]["currency"] == "usd"
