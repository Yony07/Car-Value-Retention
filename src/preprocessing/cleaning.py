"""Validate and normalize imported vehicle listings."""

from __future__ import annotations

import csv
import math
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class CleaningReport:
    """Summary of listing validation and cleaning."""

    input_rows: int
    output_rows: int
    removed_rows: int
    removal_reasons: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_text(value: Any) -> str:
    """Trim and collapse whitespace in a text value."""

    if value is None:
        return ""
    return " ".join(str(value).strip().split())


def normalize_name(value: Any) -> str:
    """Normalize make, model, and trim names without deleting punctuation."""

    text = normalize_text(value)
    if not text:
        return ""

    if text.isupper():
        return text

    known_names = {
        "bmw": "BMW",
        "gmc": "GMC",
        "kia": "KIA",
        "ram": "RAM",
        "mini": "MINI",
        "ford": "Ford",
        "honda": "Honda",
        "toyota": "Toyota",
        "chevrolet": "Chevrolet",
    }
    known_trim_aliases = {
        "le": "LE",
        "lx": "LX",
        "lt": "LT",
        "ls": "LS",
        "se": "SE",
        "sel": "SEL",
        "sr5": "SR5",
        "xle": "XLE",
        "xse": "XSE",
    }
    lower_text = text.lower()
    if lower_text in known_names:
        return known_names[lower_text]
    if lower_text in known_trim_aliases:
        return known_trim_aliases[lower_text]

    return text.title()


def _positive_number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def clean_listings(listings: Iterable[dict[str, Any]]) -> tuple[list[dict[str, Any]], CleaningReport]:
    """Clean listings and report rejected rows without mutating input records."""

    rows = list(listings)
    cleaned: list[dict[str, Any]] = []
    removal_reasons: Counter[str] = Counter()

    latest_model_year = datetime.now().year + 1

    for source_row in rows:
        row = dict(source_row)
        reasons: list[str] = []

        listing_price = _positive_number(row.get("listing_price"))
        if listing_price is None:
            reasons.append("nonpositive_or_invalid_listing_price")

        try:
            mileage = float(row.get("mileage"))
        except (TypeError, ValueError):
            mileage = -1.0
        if not math.isfinite(mileage) or mileage < 0:
            reasons.append("negative_or_invalid_mileage")

        try:
            model_year = int(row.get("model_year"))
        except (TypeError, ValueError, OverflowError):
            model_year = 0
        if model_year < 1900 or model_year > latest_model_year:
            reasons.append("invalid_model_year")

        for field in ("source", "listing_id", "make", "model", "trim", "description"):
            row[field] = normalize_text(row.get(field))
            if not row[field]:
                reasons.append(f"missing_{field}")

        if reasons:
            removal_reasons.update(reasons)
            continue

        row["source"] = normalize_text(row["source"])
        row["listing_id"] = normalize_text(row["listing_id"])
        row["make"] = normalize_name(row["make"])
        row["model"] = normalize_name(row["model"])
        row["trim"] = normalize_name(row["trim"])
        row["listing_price"] = listing_price
        row["mileage"] = mileage
        row["model_year"] = model_year
        cleaned.append(row)

    report = CleaningReport(
        input_rows=len(rows),
        output_rows=len(cleaned),
        removed_rows=len(rows) - len(cleaned),
        removal_reasons=dict(sorted(removal_reasons.items())),
    )
    return cleaned, report


def write_clean_csv(file_path: str | Path, listings: Iterable[dict[str, Any]]) -> Path:
    """Write cleaned listings to one CSV file."""

    rows = list(listings)
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames: list[str] = []
    for row in rows:
        for field in row:
            if field not in fieldnames:
                fieldnames.append(field)

    if not fieldnames:
        fieldnames = [
            "source",
            "listing_id",
            "listing_price",
            "make",
            "model",
            "model_year",
            "trim",
            "mileage",
            "description",
        ]

    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return path
