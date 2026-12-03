"""Import listing data from authorized CSV exports."""

from __future__ import annotations

import csv
import hashlib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


REQUIRED_LISTING_COLUMNS = (
    "source",
    "listing_id",
    "listing_price",
    "make",
    "model",
    "model_year",
    "trim",
    "mileage",
    "description",
)


class ListingImportError(ValueError):
    """Raised when an authorized listing export is invalid."""


@dataclass(frozen=True)
class CollectionManifestEntry:
    """Provenance record for one authorized source export."""

    source: str
    file_path: str
    sha256: str
    row_count: int


@dataclass(frozen=True)
class CollectionManifest:
    """Provenance record for a collection import."""

    entries: tuple[CollectionManifestEntry, ...]
    total_row_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sha256_file(path: str | Path) -> str:
    """Return the SHA-256 digest of an existing file."""

    file_path = Path(path)
    digest = hashlib.sha256()
    with file_path.open("rb") as source_file:
        for chunk in iter(lambda: source_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def import_authorized_csv(
    file_path: str | Path,
    *,
    source: str | None = None,
) -> list[dict[str, Any]]:
    """Read and validate a listing CSV export without modifying the source file.

    ``source`` may be supplied when the export does not contain a source column.
    Required listing fields must have non-empty values. Numeric fields are
    validated and converted to numbers.
    """

    path = Path(file_path)
    if not path.is_file():
        raise ListingImportError(f"CSV file does not exist: {path}")

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            if reader.fieldnames is None:
                raise ListingImportError(f"CSV file has no header: {path}")

            columns = set(reader.fieldnames)
            missing_columns = [
                column
                for column in REQUIRED_LISTING_COLUMNS
                if column != "source" and column not in columns
            ]
            if source is None and "source" not in columns:
                missing_columns.insert(0, "source")
            if missing_columns:
                raise ListingImportError(
                    f"Missing required columns: {', '.join(missing_columns)}"
                )

            listings: list[dict[str, Any]] = []
            for line_number, row in enumerate(reader, start=2):
                for column in REQUIRED_LISTING_COLUMNS:
                    if column == "source" and source is not None:
                        continue
                    if row.get(column) is None or not str(row[column]).strip():
                        raise ListingImportError(
                            f"{path}: line {line_number}: missing {column}"
                        )

                listing = dict(row)
                if source is not None:
                    listing["source"] = source.strip()
                    if not listing["source"]:
                        raise ListingImportError("source must not be empty")

                try:
                    listing["listing_price"] = float(listing["listing_price"])
                    listing["model_year"] = int(listing["model_year"])
                    listing["mileage"] = float(listing["mileage"])
                except (TypeError, ValueError) as error:
                    raise ListingImportError(
                        f"{path}: line {line_number}: "
                        "listing_price, model_year, and mileage must be numeric"
                    ) from error

                listings.append(listing)

            return listings
    except OSError as error:
        raise ListingImportError(f"Unable to read CSV file {path}: {error}") from error


def import_authorized_sources(
    files: list[str | Path],
    *,
    source_names: dict[str, str] | None = None,
) -> tuple[list[dict[str, Any]], CollectionManifest]:
    """Import one or more authorized exports and return their provenance.

    Raw files are opened read-only and are never modified or rewritten.
    """

    if not files:
        raise ListingImportError("At least one authorized CSV export is required")

    listings: list[dict[str, Any]] = []
    entries: list[CollectionManifestEntry] = []
    source_names = source_names or {}

    for file_path in files:
        path = Path(file_path)
        source_override = source_names.get(str(path))
        if source_override is None:
            source_override = source_names.get(str(path.resolve()))
        imported_rows = import_authorized_csv(path, source=source_override)

        if imported_rows:
            entry_source = imported_rows[0]["source"]
        else:
            entry_source = source_override or path.stem

        entries.append(
            CollectionManifestEntry(
                source=str(entry_source),
                file_path=str(path),
                sha256=sha256_file(path),
                row_count=len(imported_rows),
            )
        )
        listings.extend(imported_rows)

    manifest = CollectionManifest(
        entries=tuple(entries),
        total_row_count=len(listings),
    )
    return listings, manifest
