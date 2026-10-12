"""Calculates weekly metrics from PostgreSQL and generates a summary in Spanish using an LLM (Anthropic)
Important: raw rows are never sent to the model. Metrics are first calculated
in SQL/Python, and only those metrics are included in the prompt
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from anthropic import Anthropic
from sqlalchemy import Engine, text

from crypto_pipeline.config import Settings

logger = logging.getLogger(__name__)

_WEEKLY_METRICS_SQL = text(
    """
    WITH windowed AS (
        SELECT
            coin_id,
            symbol,
            currency,
            price,
            volume_24h,
            collected_at,
            ROW_NUMBER() OVER (
                PARTITION BY coin_id, currency ORDER BY collected_at ASC
            ) AS rn_first,
            ROW_NUMBER() OVER (
                PARTITION BY coin_id, currency ORDER BY collected_at DESC
            ) AS rn_last
        FROM crypto_market_snapshot
        WHERE collected_at BETWEEN :period_start AND :period_end
    )
    SELECT
        coin_id,
        symbol,
        currency,
        MAX(price) FILTER (WHERE rn_first = 1) AS price_start,
        MAX(price) FILTER (WHERE rn_last = 1)  AS price_end,
        MAX(price) AS price_max,
        MIN(price) AS price_min,
        AVG(volume_24h) AS avg_volume
    FROM windowed
    GROUP BY coin_id, symbol, currency
    ORDER BY coin_id, currency
    """
)


class SummaryError(RuntimeError):
    """Raised when there is insufficient data or the LLM fails"""


def compute_weekly_metrics(
    engine: Engine, period_start: datetime, period_end: datetime
) -> list[dict]:
    with engine.connect() as conn:
        rows = (
            conn.execute(
                _WEEKLY_METRICS_SQL,
                {"period_start": period_start, "period_end": period_end},
            )
            .mappings()
            .all()
        )

    metrics = []
    for row in rows:
        price_start = float(row["price_start"])
        price_end = float(row["price_end"])
        pct_change = ((price_end - price_start) / price_start) * 100 if price_start else None

        metrics.append(
            {
                "coin_id": row["coin_id"],
                "symbol": row["symbol"],
                "currency": row["currency"],
                "price_start": price_start,
                "price_end": price_end,
                "price_max": float(row["price_max"]),
                "price_min": float(row["price_min"]),
                "avg_volume": float(row["avg_volume"]) if row["avg_volume"] is not None else None,
                "pct_change": round(pct_change, 2) if pct_change is not None else None,
            }
        )

    if not metrics:
        raise SummaryError(
            "There are no snapshots in the requested date range"
            "Did you already run `make run` at least a couple of times this week?"
        )

    return metrics


def _build_prompt(metrics: list[dict], period_start: datetime, period_end: datetime) -> str:
    reference_currency = (
        "usd" if any(m["currency"] == "usd" for m in metrics) else metrics[0]["currency"]
    )
    ranked = sorted(
        (m for m in metrics if m["currency"] == reference_currency and m["pct_change"] is not None),
        key=lambda m: m["pct_change"],
    )
    best = ranked[-1] if ranked else None
    worst = ranked[0] if ranked else None

    lines = [
        "Eres un asistente que redacta resúmenes breves de mercado cripto en español.",
        "",
        f"Periodo analizado: {period_start:%Y-%m-%d} a {period_end:%Y-%m-%d}.",
        "",
        "Métricas calculadas (son las únicas cifras que puedes usar):",
    ]
    for m in metrics:
        lines.append(
            f"- {m['symbol']} ({m['currency'].upper()}): "
            f"precio inicial {m['price_start']:.2f}, precio final {m['price_end']:.2f}, "
            f"variación {m['pct_change']}%, máximo {m['price_max']:.2f}, "
            f"mínimo {m['price_min']:.2f}."
        )

    if best and worst:
        lines.append("")
        lines.append(
            f"Mejor desempeño en {reference_currency.upper()}: {best['symbol']} ({best['pct_change']}%). "
            f"Peor desempeño: {worst['symbol']} ({worst['pct_change']}%)."
        )

    lines += [
        "",
        "Instrucciones estrictas:",
        "- Usa únicamente los datos suministrados arriba, no inventes cifras.",
        "- No inventes noticias, causas del mercado ni recomendaciones de inversión.",
        "- Si algo no se puede determinar con estos datos, dilo explícitamente.",
        "- Tono profesional, claro y breve (máximo 120 palabras).",
        "- Termina siempre con: 'Este contenido es informativo y no constituye asesoría financiera.'",
    ]
    return "\n".join(lines)


def generate_summary(
    metrics: list[dict], period_start: datetime, period_end: datetime, settings: Settings
) -> str:
    if not settings.anthropic_api_key:
        raise SummaryError(
            "Missing ANTHROPIC_API_KEY in the .env. Without this key, the summary cannot be generated with the LLM"
        )

    prompt = _build_prompt(metrics, period_start, period_end)
    client = Anthropic(api_key=settings.anthropic_api_key)

    logger.info("Requesting summary from model %s...", settings.anthropic_model)
    response = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )

    text_blocks = [block.text for block in response.content if block.type == "text"]
    summary_text = "\n".join(text_blocks).strip()

    if not summary_text:
        raise SummaryError("The LLM returned an empty summary. Check the model response for errors")

    logger.info("Summary generated (%d characters).", len(summary_text))
    return summary_text


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
