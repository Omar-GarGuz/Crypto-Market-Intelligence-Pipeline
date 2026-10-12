"""Validate the transformed DataFrame before loading it into the database
Uses pandera to declare the rules explicitly and readably
If something doesn't comply, it fails loudly instead of saving corrupt data
"""

from __future__ import annotations

import logging

import pandas as pd
import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

logger = logging.getLogger(__name__)


class ValidationError(RuntimeError):
    """Raised when the DataFrame does not meet the expected schema"""


snapshot_schema = DataFrameSchema(
    {
        "coin_id": Column(str, Check.str_length(min_value=1), nullable=False),
        "symbol": Column(str, Check.str_length(min_value=1), nullable=False),
        "currency": Column(str, Check.str_length(min_value=2, max_value=10), nullable=False),
        "price": Column(float, Check.gt(0), nullable=False, coerce=True),
        "market_cap": Column(float, Check.ge(0), nullable=True, coerce=True),
        "volume_24h": Column(float, Check.ge(0), nullable=True, coerce=True),
        "change_24h_pct": Column(float, nullable=True, coerce=True),
        "collected_at": Column("datetime64[ns, UTC]", nullable=False, coerce=True),
    },
    strict=True,  # reject any columns not explicitly listed in the schema
)


def validate_snapshot(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        raise ValidationError(
            "The DataFrame is empty. Check the extraction/transform phase before continuing"
        )

    try:
        validated = snapshot_schema.validate(df, lazy=True)
    except pa.errors.SchemaErrors as exc:
        logger.error("Validation failures found:\n%s", exc.failure_cases)
        raise ValidationError(
            f"The DataFrame did not pass validation ({len(exc.failure_cases)} "
            f"rows with issues). Check the logs for details"
        ) from exc

    logger.info("Validation successful: %d rows comply with the schema", len(validated))
    return validated
