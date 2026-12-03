"""Deduplicate cleaned vehicle listings."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class DeduplicationReport:
    """Summary of VIN and source/listing identity deduplication."""

    input_rows: int
    output_rows: int
    duplicate_rows: int
    duplicate_reasons: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_vin(value: Any) -> str:
    """Normalize a VIN while leaving absent or invalid placeholders available
    for source/listing fallback identity."""

    if value is None:
        return ""

    normalized = "".join(
        character for character in str(value).strip().upper()
        if character.isalnum()
    )
    if len(normalized) != 17:
        return ""
    return normalized


def deduplicate_listings(
    listings: Iterable[dict[str, Any]],
) -> tuple[list[dict[str, Any]], DeduplicationReport]:
    """Deduplicate listings by VIN first, then by source and listing identity.

    The first listing encountered for a key is retained. Input dictionaries are
    not mutated.
    """

    rows = list(listings)
    unique_rows: list[dict[str, Any]] = []
    seen_vins: set[str] = set()
    seen_listing_ids: set[tuple[str, str]] = set()
    duplicate_reasons: Counter[str] = Counter()

    for source_row in rows:
        row = dict(source_row)
        vin = normalize_vin(row.get("vin"))

        if vin:
            row["vin"] = vin
            if vin in seen_vins:
                duplicate_reasons["duplicate_vin"] += 1
                continue
            seen_vins.add(vin)
        else:
            row.pop("vin", None)

        source = str(row.get("source", "")).strip().upper()
        listing_id = str(row.get("listing_id", "")).strip()
        listing_identity = (source, listing_id)

        if not listing_id:
            duplicate_reasons["missing_listing_id"] += 1
            continue

        if listing_identity in seen_listing_ids:
            duplicate_reasons["duplicate_source_listing_id"] += 1
            continue

        seen_listing_ids.add(listing_identity)
        unique_rows.append(row)

    report = DeduplicationReport(
        input_rows=len(rows),
        output_rows=len(unique_rows),
        duplicate_rows=len(rows) - len(unique_rows),
        duplicate_reasons=dict(sorted(duplicate_reasons.items())),
    )
    return unique_rows, report
