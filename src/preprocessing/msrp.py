"""Join listing exports to an authorized historical MSRP lookup."""

from __future__ import annotations

import csv
import math
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

from .cleaning import normalize_name


REQUIRED_MSRP_COLUMNS = (
    "make",
    "model",
    "model_year",
    "trim",
    "original_msrp",
    "msrp_source_url",
)


@dataclass(frozen=True)
class MSRPJoinReport:
    """Summary of the listing-to-MSRP exact join."""

    listing_rows: int
    msrp_rows: int
    output_rows: int
    excluded_rows: int
    exclusion_reasons: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class MSRPImportError(ValueError):
    """Raised when an MSRP lookup is missing required data."""


def import_msrp(file_path: str | Path) -> list[dict[str, Any]]:
    """Import and validate a historical MSRP lookup from CSV."""

    path = Path(file_path)
    if not path.is_file():
        raise MSRPImportError(f"MSRP CSV file does not exist: {path}")

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            if reader.fieldnames is None:
                raise MSRPImportError(f"MSRP CSV file has no header: {path}")

            missing = [
                column
                for column in REQUIRED_MSRP_COLUMNS
                if column not in set(reader.fieldnames)
            ]
            if missing:
                raise MSRPImportError(
                    f"Missing required MSRP columns: {', '.join(missing)}"
                )

            rows: list[dict[str, Any]] = []
            for line_number, source_row in enumerate(reader, start=2):
                row = dict(source_row)
                for column in REQUIRED_MSRP_COLUMNS:
                    value = row.get(column)
                    if value is None or not str(value).strip():
                        raise MSRPImportError(
                            f"{path}: line {line_number}: missing {column}"
                        )

                try:
                    model_year = int(row["model_year"])
                    original_msrp = float(row["original_msrp"])
                except (TypeError, ValueError, OverflowError) as error:
                    raise MSRPImportError(
                        f"{path}: line {line_number}: "
                        "model_year and original_msrp must be numeric"
                    ) from error

                if not math.isfinite(original_msrp) or original_msrp <= 0:
                    raise MSRPImportError(
                        f"{path}: line {line_number}: "
                        "original_msrp must be positive"
                    )

                row["make"] = normalize_name(row["make"])
                row["model"] = normalize_name(row["model"])
                row["trim"] = normalize_name(row["trim"])
                row["model_year"] = model_year
                row["original_msrp"] = original_msrp
                rows.append(row)

            return rows
    except OSError as error:
        raise MSRPImportError(f"Unable to read MSRP CSV file {path}: {error}") from error


def msrp_key(row: dict[str, Any]) -> tuple[str, str, int, str]:
    """Build the exact normalized historical-MSRP key."""

    return (
        normalize_name(row.get("make")),
        normalize_name(row.get("model")),
        int(row["model_year"]),
        normalize_name(row.get("trim")),
    )


def join_msrp(
    listings: Iterable[dict[str, Any]],
    msrp_rows: Iterable[dict[str, Any]],
) -> tuple[list[dict[str, Any]], MSRPJoinReport]:
    """Exact-match listings to MSRP and calculate listing-price retention."""

    listing_rows = list(listings)
    msrp_lookup_rows = list(msrp_rows)
    msrp_lookup: dict[tuple[str, str, int, str], dict[str, Any]] = {}

    for msrp_row in msrp_lookup_rows:
        key = msrp_key(msrp_row)
        msrp_lookup.setdefault(key, dict(msrp_row))

    integrated: list[dict[str, Any]] = []
    exclusions: Counter[str] = Counter()

    for source_row in listing_rows:
        row = dict(source_row)
        try:
            key = msrp_key(row)
        except (KeyError, TypeError, ValueError):
            exclusions["invalid_listing_join_key"] += 1
            continue

        msrp_row = msrp_lookup.get(key)
        if msrp_row is None:
            exclusions["unmatched_msrp"] += 1
            continue

        try:
            listing_price = float(row["listing_price"])
            original_msrp = float(msrp_row["original_msrp"])
        except (KeyError, TypeError, ValueError):
            exclusions["invalid_price_or_msrp"] += 1
            continue

        if (
            not math.isfinite(listing_price)
            or listing_price <= 0
            or not math.isfinite(original_msrp)
            or original_msrp <= 0
        ):
            exclusions["nonpositive_or_invalid_price"] += 1
            continue

        row["original_msrp"] = original_msrp
        row["msrp_source_url"] = msrp_row["msrp_source_url"]
        row["retention_ratio"] = listing_price / original_msrp
        integrated.append(row)

    report = MSRPJoinReport(
        listing_rows=len(listing_rows),
        msrp_rows=len(msrp_lookup_rows),
        output_rows=len(integrated),
        excluded_rows=len(listing_rows) - len(integrated),
        exclusion_reasons=dict(sorted(exclusions.items())),
    )
    return integrated, report
