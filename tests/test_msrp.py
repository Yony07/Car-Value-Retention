import csv
import tempfile
import unittest
from pathlib import Path

from src.preprocessing.msrp import (
    MSRPImportError,
    import_msrp,
    join_msrp,
)


class MSRPJoinTests(unittest.TestCase):
    def listing(self) -> dict:
        return {
            "source": "authorized-export",
            "listing_id": "listing-1",
            "listing_price": 24500.0,
            "make": "Toyota",
            "model": "Camry",
            "model_year": 2021,
            "trim": "LE",
            "mileage": 32000.0,
            "description": "One owner",
        }

    def msrp_row(self) -> dict:
        return {
            "make": "toyota",
            "model": "camry",
            "model_year": 2021,
            "trim": "le",
            "original_msrp": 35000.0,
            "msrp_source_url": "https://example.com/msrp",
        }

    def test_exact_join_calculates_retention_ratio(self) -> None:
        integrated, report = join_msrp([self.listing()], [self.msrp_row()])

        self.assertEqual(len(integrated), 1)
        self.assertAlmostEqual(integrated[0]["retention_ratio"], 24500.0 / 35000.0)
        self.assertEqual(integrated[0]["original_msrp"], 35000.0)
        self.assertEqual(report.output_rows, 1)

    def test_unmatched_listing_is_excluded(self) -> None:
        listing = self.listing()
        listing["trim"] = "XLE"

        integrated, report = join_msrp([listing], [self.msrp_row()])

        self.assertEqual(integrated, [])
        self.assertEqual(report.exclusion_reasons["unmatched_msrp"], 1)

    def test_nonpositive_msrp_is_excluded_by_import_validation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "msrp.csv"
            row = self.msrp_row()
            row["original_msrp"] = "0"
            with path.open("w", encoding="utf-8", newline="") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=row)
                writer.writeheader()
                writer.writerow(row)

            with self.assertRaisesRegex(MSRPImportError, "positive"):
                import_msrp(path)

    def test_import_requires_msrp_columns(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "msrp.csv"
            with path.open("w", encoding="utf-8", newline="") as csv_file:
                csv_file.write("make,model\nToyota,Camry\n")

            with self.assertRaisesRegex(MSRPImportError, "Missing required MSRP"):
                import_msrp(path)

    def test_import_normalizes_join_values(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "msrp.csv"
            row = self.msrp_row()
            with path.open("w", encoding="utf-8", newline="") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=row)
                writer.writeheader()
                writer.writerow(row)

            rows = import_msrp(path)

        self.assertEqual(rows[0]["make"], "Toyota")
        self.assertEqual(rows[0]["model"], "Camry")
        self.assertEqual(rows[0]["trim"], "LE")


if __name__ == "__main__":
    unittest.main()
