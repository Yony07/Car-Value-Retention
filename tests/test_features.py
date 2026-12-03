import csv
import tempfile
import unittest
from pathlib import Path

from src.features.description_features import generate_description_features
from src.features.feature_pipeline import (
    FeatureInputError,
    generate_features,
    read_integrated_csv,
    write_feature_csv,
)
from src.features.numeric_features import generate_numeric_features


class FeatureGenerationTests(unittest.TestCase):
    def row(self) -> dict:
        return {
            "listing_price": 24500.0,
            "retention_ratio": 0.7,
            "make": "Toyota",
            "model": "Camry",
            "model_year": 2021,
            "trim": "LE",
            "mileage": 32000.0,
            "description": "One owner with full service history",
        }

    def test_description_features_are_generated(self) -> None:
        featured = generate_description_features([self.row()])

        self.assertEqual(featured[0]["one_owner_mentioned"], 1)
        self.assertEqual(featured[0]["service_records_mentioned"], 1)

    def test_description_feature_is_zero_when_not_mentioned(self) -> None:
        row = self.row()
        row["description"] = "Clean exterior and good tires"

        featured = generate_description_features([row])

        self.assertEqual(featured[0]["one_owner_mentioned"], 0)
        self.assertEqual(featured[0]["service_records_mentioned"], 0)

    def test_numeric_features_are_generated(self) -> None:
        featured = generate_numeric_features([self.row()], reference_year=2026)

        self.assertEqual(featured[0]["vehicle_age_years"], 5)
        self.assertEqual(featured[0]["mileage_per_year"], 6400.0)

    def test_feature_report_excludes_target_and_leakage_columns(self) -> None:
        featured, report = generate_features([self.row()], reference_year=2026)

        self.assertEqual(len(featured), 1)
        self.assertIn("listing_price", report.excluded_predictor_columns)
        self.assertIn("retention_ratio", report.excluded_predictor_columns)
        self.assertNotIn("listing_price", featured[0].get("_predictor_columns", []))

    def test_integrated_csv_reader_validates_numeric_columns(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "integrated.csv"
            row = self.row()
            with path.open("w", encoding="utf-8", newline="") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=row)
                writer.writeheader()
                writer.writerow(row)

            rows = read_integrated_csv(path)
            featured, _ = generate_features(rows, reference_year=2026)
            output = write_feature_csv(
                Path(temporary_directory) / "featured.csv",
                featured,
            )

            self.assertEqual(len(rows), 1)
            self.assertTrue(output.is_file())

    def test_integrated_csv_reader_rejects_missing_feature_column(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "integrated.csv"
            path.write_text("listing_price,retention_ratio\n24500,0.7\n", encoding="utf-8")

            with self.assertRaisesRegex(FeatureInputError, "Missing required"):
                read_integrated_csv(path)


if __name__ == "__main__":
    unittest.main()
