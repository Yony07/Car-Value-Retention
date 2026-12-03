"""Generate meaningful boolean features from listing descriptions."""

from __future__ import annotations

import re
from typing import Any, Iterable


DESCRIPTION_FEATURE_NAMES = (
    "one_owner_mentioned",
    "service_records_mentioned",
)


def description_feature_names() -> tuple[str, ...]:
    """Return the description-derived feature column names."""

    return DESCRIPTION_FEATURE_NAMES


def generate_description_features(
    listings: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Add two description-derived flags without changing source text."""

    one_owner_patterns = (
        r"\bone[- ]owner\b",
        r"\bsingle[- ]owner\b",
        r"\boriginal owner\b",
    )
    service_patterns = (
        r"\bservice records?\b",
        r"\bmaintenance records?\b",
        r"\bdealer[- ]?serviced\b",
        r"\bfull[- ]?service history\b",
    )

    generated: list[dict[str, Any]] = []
    for source_row in listings:
        row = dict(source_row)
        description = str(row.get("description", "")).lower()

        row["one_owner_mentioned"] = int(
            any(re.search(pattern, description) for pattern in one_owner_patterns)
        )
        row["service_records_mentioned"] = int(
            any(re.search(pattern, description) for pattern in service_patterns)
        )
        generated.append(row)

    return generated
