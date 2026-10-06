"""Charge and validate the project configuration from environment variables
All other code imports the configuration from this module instead of reading 
`os.environ` directly, to have a single source of truth and fail fast if 
something essential is missing
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


class ConfigError(RuntimeError):
    """Raised when a required environment variable is missing"""


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ConfigError(
            f"Missing required environment variable '{name}'"
            f"Check the .env file (use .env.example as a reference)"
        )
    return value


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_env: str
    log_level: str
    timezone: str

    database_url: str

    coingecko_base_url: str
    coingecko_api_key: str | None
    coin_ids: list[str]
    vs_currencies: list[str]
    request_timeout_seconds: int

    anthropic_api_key: str | None
    anthropic_model: str

    #manual mapping coin_id -> symbol, because the CoinGecko "simple/price" endpoint
    #from CoinGecko does not return the symbol (btc, eth, sol) directly
    coin_symbols: dict[str, str] = field(
        default_factory=lambda: {
            "bitcoin": "BTC",
            "ethereum": "ETH",
            "solana": "SOL",
        }
    )


def load_settings() -> Settings:
    """Builds a validated Settings object. Raises ConfigError if something is missing or malformed"""
    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        timezone=os.getenv("TZ", "America/Bogota"),
        database_url=_require("DATABASE_URL"),
        coingecko_base_url=os.getenv(
            "COINGECKO_BASE_URL", "https://api.coingecko.com/api/v3"
        ),
        coingecko_api_key=os.getenv("COINGECKO_API_KEY") or None,
        coin_ids=_split_csv(os.getenv("CRYPTO_COIN_IDS", "bitcoin,ethereum,solana")),
        vs_currencies=_split_csv(os.getenv("CRYPTO_VS_CURRENCIES", "usd,cop")),
        request_timeout_seconds=int(os.getenv("REQUEST_TIMEOUT_SECONDS", "15")),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
        anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
    )
