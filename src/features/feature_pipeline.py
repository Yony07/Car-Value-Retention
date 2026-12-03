"""Apply description and numeric feature generation to integrated listings."""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .description_features import generate_description_features
from .numeric_features import generate_numeric_features


TARGET_AND_LEAKAGE_COLUMNS = frozenset(
    {
        "listing_price",
        "retention_ratio",
        "depreciation_percentage",
    }
)


@dataclass(frozen=True)
class FeatureReport:
    input_rows: int
    output_rows: int
    generated_features: tuple[str, ...]
    excluded_predictor_columns: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class FeatureInputError(ValueError):
    """Raised when an integrated feature input is invalid."""


def generate_features(
    listings: Iterable[dict[str, Any]],
    *,
    reference_year: int | None = None,
) -> tuple[list[dict[str, Any]], FeatureReport]:
    """Generate model features and identify target/leakage columns."""

    rows = list(listings)
    if reference_year is None:
        reference_year = datetime.now().year

    with_numeric_features = generate_numeric_features(
        rows,
        reference_year=reference_year,
    )
    featured = generate_description_features(with_numeric_features)

    generated_features = (
        "one_owner_mentioned",
        "service_records_mentioned",
        "vehicle_age_years",
        "mileage_per_year",
    )
    excluded = sorted(
        column
        for column in TARGET_AND_LEAKAGE_COLUMNS
        if rows and column in rows[0]
    )

    return featured, FeatureReport(
        input_rows=len(rows),
        output_rows=len(featured),
        generated_features=generated_features,
        excluded_predictor_columns=tuple(excluded),
    )


def read_integrated_csv(file_path: str | Path) -> list[dict[str, Any]]:
    """Read an integrated listing CSV for feature generation."""

    path = Path(file_path)
    if not path.is_file():
        raise FeatureInputError(f"Integrated CSV file does not exist: {path}")

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            if reader.fieldnames is None:
                raise FeatureInputError(f"Integrated CSV has no header: {path}")

            missing = [
                column
                for column in ("model_year", "mileage", "description")
                if column not in set(reader.fieldnames)
            ]
            if missing:
                raise FeatureInputError(
                    f"Missing required feature columns: {', '.join(missing)}"
                )

            rows: list[dict[str, Any]] = []
            for line_number, row in enumerate(reader, start=2):
                try:
                    row["model_year"] = int(row["model_year"])
                    row["mileage"] = float(row["mileage"])
                except (KeyError, TypeError, ValueError, OverflowError) as error:
                    raise FeatureInputError(
                        f"{path}: line {line_number}: "
                        "model_year and mileage must be numeric"
                    ) from error
                rows.append(row)

            return rows
    except OSError as error:
        raise FeatureInputError(f"Unable to read integrated CSV: {error}") from error


def write_feature_csv(
    file_path: str | Path,
    listings: Iterable[dict[str, Any]],
) -> Path:
    """Write a featured integrated dataset to CSV."""

    rows = list(listings)
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames: list[str] = []
    for row in rows:
        for field in row:
            if field not in fieldnames:
                fieldnames.append(field)

    if not fieldnames:
        raise FeatureInputError("Cannot write a feature CSV without input rows")

    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return path
