import unittest
import tempfile
from pathlib import Path

from src.preprocessing.cleaning import clean_listings, normalize_name, write_clean_csv


class ListingCleaningTests(unittest.TestCase):
    def valid_row(self) -> dict:
        return {
            "source": " authorized_export ",
            "listing_id": " listing-001 ",
            "listing_price": "24500",
            "make": " toyota ",
            "model": " camry ",
            "model_year": "2021",
            "trim": " le ",
            "mileage": "32000",
            "description": "  One owner,   service records available ",
        }

    def test_normalizes_text_and_numeric_values(self) -> None:
        cleaned, report = clean_listings([self.valid_row()])

        self.assertEqual(report.input_rows, 1)
        self.assertEqual(report.output_rows, 1)
        self.assertEqual(cleaned[0]["source"], "authorized_export")
        self.assertEqual(cleaned[0]["make"], "Toyota")
        self.assertEqual(cleaned[0]["model"], "Camry")
        self.assertEqual(cleaned[0]["trim"], "LE")
        self.assertEqual(cleaned[0]["listing_price"], 24500.0)
        self.assertEqual(cleaned[0]["mileage"], 32000.0)
        self.assertEqual(cleaned[0]["model_year"], 2021)
        self.assertEqual(
            cleaned[0]["description"],
            "One owner, service records available",
        )

    def test_removes_nonpositive_price(self) -> None:
        row = self.valid_row()
        row["listing_price"] = "0"

        cleaned, report = clean_listings([row])

        self.assertEqual(cleaned, [])
        self.assertEqual(report.removed_rows, 1)
        self.assertEqual(
            report.removal_reasons["nonpositive_or_invalid_listing_price"],
            1,
        )

    def test_removes_negative_mileage(self) -> None:
        row = self.valid_row()
        row["mileage"] = "-1"

        cleaned, report = clean_listings([row])

        self.assertEqual(cleaned, [])
        self.assertEqual(report.removal_reasons["negative_or_invalid_mileage"], 1)

    def test_removes_invalid_model_year(self) -> None:
        row = self.valid_row()
        row["model_year"] = "1800"

        cleaned, report = clean_listings([row])

        self.assertEqual(cleaned, [])
        self.assertEqual(report.removal_reasons["invalid_model_year"], 1)

    def test_preserves_known_make_acronyms(self) -> None:
        self.assertEqual(normalize_name("bmw"), "BMW")
        self.assertEqual(normalize_name("gmc"), "GMC")

    def test_missing_required_text_is_rejected(self) -> None:
        row = self.valid_row()
        row["description"] = " "

        cleaned, report = clean_listings([row])

        self.assertEqual(cleaned, [])
        self.assertEqual(report.removal_reasons["missing_description"], 1)

    def test_nonfinite_values_are_rejected(self) -> None:
        row = self.valid_row()
        row["listing_price"] = "nan"
        row["mileage"] = "inf"

        cleaned, report = clean_listings([row])

        self.assertEqual(cleaned, [])
        self.assertIn("nonpositive_or_invalid_listing_price", report.removal_reasons)
        self.assertIn("negative_or_invalid_mileage", report.removal_reasons)

    def test_writes_cleaned_rows_to_csv(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "processed" / "cleaned.csv"
            cleaned, _ = clean_listings([self.valid_row()])

            output_path = write_clean_csv(path, cleaned)

            self.assertTrue(output_path.is_file())


if __name__ == "__main__":
    unittest.main()
