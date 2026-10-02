--if this doesnts rrun you can copy the querys and paste in the supabase sql ediot
--before running the pipeline for the first time: also you hace to set the DATABASE_URL in the .env file
--run the make psql command to connect to the database and then run the command \i sql/001_schema.sql to execute this script
CREATE TABLE IF NOT EXISTS crypto_market_snapshot (
    id BIGSERIAL PRIMARY KEY,
    coin_id VARCHAR(100) NOT NULL,
    symbol VARCHAR(30) NOT NULL,
    currency VARCHAR(10) NOT NULL,
    price NUMERIC(24, 8) NOT NULL,
    market_cap NUMERIC(30, 2),
    volume_24h NUMERIC(30, 2),
    change_24h_pct NUMERIC(12, 6),
    collected_at TIMESTAMPTZ NOT NULL,

    CONSTRAINT uq_crypto_snapshot UNIQUE (coin_id, currency, collected_at)
);

CREATE INDEX IF NOT EXISTS idx_crypto_snapshot_coin_time
    ON crypto_market_snapshot (coin_id, collected_at DESC);

CREATE TABLE IF NOT EXISTS crypto_market_summary (
    id BIGSERIAL PRIMARY KEY,
    summary_date DATE NOT NULL,
    period_start TIMESTAMPTZ,
    period_end TIMESTAMPTZ,
    summary_text TEXT NOT NULL,
    model_name VARCHAR(150),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_market_summary_date UNIQUE (summary_date)
);
