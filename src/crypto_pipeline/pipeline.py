"""Pipeline entry point.
Usage:

    python -m crypto_pipeline.pipeline collect     # fetch current prices and save them
    python -m crypto_pipeline.pipeline summarize   # generate weekly summary with LLM

These commands are run via `cron` on the host (see Makefile: `make run` / `make summarize`),
NOT from inside the n8n container —n8n does not have Python installed. n8n connects
to the same database (Supabase) with its own native Postgres node only
to monitor that these commands are indeed running, and alert if not
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import timedelta

from crypto_pipeline import extract, load, transform, validate
from crypto_pipeline.config import ConfigError, load_settings
from crypto_pipeline.logging_config import setup_logging
from crypto_pipeline.summary import SummaryError, compute_weekly_metrics, generate_summary, utcnow

logger = logging.getLogger(__name__)


def run_collect() -> int:
    settings = load_settings()
    setup_logging(settings.log_level)

    logger.info("=== Start the collection of snapshot ===")
    try:
        run_ts = utcnow()
        raw_data = extract.fetch_current_prices(settings)
        df = transform.raw_json_to_dataframe(raw_data, settings, collected_at=run_ts)
        validated_df = validate.validate_snapshot(df)

        engine = load.get_engine(settings)
        load.load_snapshot(validated_df, engine)

    except (extract.ExtractionError, validate.ValidationError) as exc:
        logger.error("Collection failed: %s", exc)
        return 1
    except Exception:
        logger.exception("Unexpected error during collection")
        return 1

    logger.info("=== Collection completed successfully ===")
    return 0


def run_summarize() -> int:
    settings = load_settings()
    setup_logging(settings.log_level)

    logger.info("=== Starting the generation of weekly summary ===")
    try:
        engine = load.get_engine(settings)
        period_end = utcnow()
        period_start = period_end - timedelta(days=7)

        metrics = compute_weekly_metrics(engine, period_start, period_end)
        summary_text = generate_summary(metrics, period_start, period_end, settings)

        load.load_summary(
            engine=engine,
            summary_date=period_end.date(),
            period_start=period_start,
            period_end=period_end,
            summary_text=summary_text,
            # model selection
            model_name=(
                settings.gemini_model
                if settings.llm_provider == "gemini"
                else (
                    settings.groq_model
                    if settings.llm_provider == "groq"
                    else settings.anthropic_model
                )
            ),
        )

        logger.info("Weekly summary generated:\n%s", summary_text)

    except SummaryError as exc:
        logger.error("Generation of weekly summary failed: %s", exc)
        return 1
    except Exception:
        logger.exception("Unexpected error during the generation of the weekly summary")
        return 1

    logger.info("=== Weekly summary completed successfully ===")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Crypto Market Intelligence Pipeline")
    parser.add_argument("command", choices=["collect", "summarize"])
    args = parser.parse_args()

    try:
        if args.command == "collect":
            return run_collect()
        return run_summarize()
    except ConfigError as exc:
        # Happens before logging is configured, so we use print
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
