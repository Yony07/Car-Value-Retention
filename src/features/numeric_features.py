"""Generate age and mileage-derived numeric features."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable


def generate_numeric_features(
    listings: Iterable[dict[str, Any]],
    *,
    reference_year: int | None = None,
) -> list[dict[str, Any]]:
    """Add vehicle age and mileage-per-year features."""

    if reference_year is None:
        reference_year = datetime.now().year

    generated: list[dict[str, Any]] = []
    for source_row in listings:
        row = dict(source_row)

        try:
            model_year = int(row["model_year"])
        except (KeyError, TypeError, ValueError, OverflowError):
            model_year = 0

        try:
            mileage = float(row["mileage"])
        except (KeyError, TypeError, ValueError, OverflowError):
            mileage = 0.0

        if model_year > 0:
            age_years = max(0, reference_year - model_year)
        else:
            age_years = 0

        row["vehicle_age_years"] = age_years
        row["mileage_per_year"] = (
            mileage / max(1, age_years)
            if mileage >= 0
            else 0.0
        )
        generated.append(row)

    return generated
