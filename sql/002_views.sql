--this one is after the run the schema, then you can run \i sql/002_views.sql
--this is the view that will be used in Power BI to show the weekly change of crypto prices
CREATE OR REPLACE VIEW v_crypto_weekly_change AS
WITH windowed AS (
    SELECT
        coin_id,
        symbol,
        currency,
        price,
        collected_at,
        ROW_NUMBER() OVER (
            PARTITION BY coin_id, currency ORDER BY collected_at ASC
        ) AS rn_first,
        ROW_NUMBER() OVER (
            PARTITION BY coin_id, currency ORDER BY collected_at DESC
        ) AS rn_last
    FROM crypto_market_snapshot
    WHERE collected_at >= NOW() - INTERVAL '7 days'
)
SELECT
    coin_id,
    symbol,
    currency,
    MAX(price) FILTER (WHERE rn_first = 1) AS price_start,
    MAX(price) FILTER (WHERE rn_last = 1)  AS price_end,
    ROUND(
        (
            (MAX(price) FILTER (WHERE rn_last = 1) - MAX(price) FILTER (WHERE rn_first = 1))
            / NULLIF(MAX(price) FILTER (WHERE rn_first = 1), 0)
        ) * 100,
        2
    ) AS pct_change_7d
FROM windowed
GROUP BY coin_id, symbol, currency;
