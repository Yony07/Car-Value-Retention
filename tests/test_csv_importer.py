import csv
import tempfile
import unittest
from pathlib import Path

from src.collection.csv_importer import (
    ListingImportError,
    import_authorized_csv,
    import_authorized_sources,
)


class AuthorizedCsvImporterTests(unittest.TestCase):
    def write_csv(self, directory: Path, fieldnames: list[str], rows: list[dict]) -> Path:
        path = directory / "listings.csv"
        with path.open("w", encoding="utf-8", newline="") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def valid_row(self) -> dict[str, str]:
        return {
            "source": "authorized_export",
            "listing_id": "listing-001",
            "listing_price": "24500",
            "make": "Toyota",
            "model": "Camry",
            "model_year": "2021",
            "trim": "LE",
            "mileage": "32000",
            "description": "One owner, service records available",
        }

    def test_imports_and_normalizes_numeric_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            path = self.write_csv(directory, list(self.valid_row()), [self.valid_row()])

            listings = import_authorized_csv(path)

        self.assertEqual(len(listings), 1)
        self.assertEqual(listings[0]["listing_price"], 24500.0)
        self.assertEqual(listings[0]["model_year"], 2021)
        self.assertEqual(listings[0]["mileage"], 32000.0)

    def test_accepts_source_override_for_source_columnless_export(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            row = self.valid_row()
            del row["source"]
            path = self.write_csv(directory, list(row), [row])

            listings = import_authorized_csv(path, source="authorized_export")

        self.assertEqual(listings[0]["source"], "authorized_export")

    def test_rejects_missing_required_column(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            row = self.valid_row()
            del row["description"]
            path = self.write_csv(directory, list(row), [row])

            with self.assertRaisesRegex(ListingImportError, "description"):
                import_authorized_csv(path)

    def test_rejects_missing_required_value(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            row = self.valid_row()
            row["listing_price"] = ""
            path = self.write_csv(directory, list(row), [row])

            with self.assertRaisesRegex(ListingImportError, "listing_price"):
                import_authorized_csv(path)

    def test_rejects_invalid_numeric_value(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            row = self.valid_row()
            row["mileage"] = "unknown"
            path = self.write_csv(directory, list(row), [row])

            with self.assertRaisesRegex(ListingImportError, "numeric"):
                import_authorized_csv(path)

    def test_imports_multiple_sources_and_builds_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            first_row = self.valid_row()
            second_row = self.valid_row()
            second_row["listing_id"] = "listing-002"
            second_row["source"] = "second_source"

            first_path = self.write_csv(directory, list(first_row), [first_row])
            second_path = directory / "second.csv"
            with second_path.open("w", encoding="utf-8", newline="") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=list(second_row))
                writer.writeheader()
                writer.writerows([second_row])

            listings, manifest = import_authorized_sources([first_path, second_path])

        self.assertEqual(len(listings), 2)
        self.assertEqual(manifest.total_row_count, 2)
        self.assertEqual(len(manifest.entries), 2)
        self.assertTrue(manifest.entries[0].sha256)
        self.assertEqual(manifest.entries[0].row_count, 1)

    def test_rejects_empty_source_file_list(self) -> None:
        with tempfile.TemporaryDirectory():
            with self.assertRaisesRegex(ListingImportError, "At least one"):
                import_authorized_sources([])

    def test_import_preserves_raw_export_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            row = self.valid_row()
            path = self.write_csv(directory, list(row), [row])
            original_bytes = path.read_bytes()

            import_authorized_sources([path])

            self.assertEqual(path.read_bytes(), original_bytes)


if __name__ == "__main__":
    unittest.main()
