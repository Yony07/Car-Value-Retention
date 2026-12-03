import unittest

from src.models.training import (
    MINIMUM_ROWS,
    ModelTrainingError,
    train_baseline_models,
)


class BaselineTrainingTests(unittest.TestCase):
    def dataset(self) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for index in range(MINIMUM_ROWS + 10):
            age = 1 + (index % 8)
            mileage = 8000 + index * 1500
            retention = 0.82 - (age * 0.025) - (mileage / 1_000_000)
            rows.append(
                {
                    "make": "Toyota" if index % 2 == 0 else "Honda",
                    "model": "Camry" if index % 2 == 0 else "Civic",
                    "model_year": str(2026 - age),
                    "trim": "LE",
                    "mileage": str(mileage),
                    "vehicle_age_years": str(age),
                    "mileage_per_year": str(mileage / age),
                    "one_owner_mentioned": str(index % 2),
                    "service_records_mentioned": str(index % 3 == 0),
                    "listing_price": str(20000 + index * 100),
                    "retention_ratio": str(retention),
                }
            )
        return rows

    def test_trains_three_baseline_models(self) -> None:
        metrics, report = train_baseline_models(self.dataset())

        self.assertEqual(
            set(metrics),
            {"linear_regression", "random_forest", "gradient_boosting"},
        )
        self.assertIn("MAE", metrics["linear_regression"])
        self.assertIn("RMSE", metrics["linear_regression"])
        self.assertIn("R2", metrics["linear_regression"])
        self.assertEqual(report.training_rows + report.test_rows, len(self.dataset()))

    def test_rejects_insufficient_dataset(self) -> None:
        with self.assertRaisesRegex(ModelTrainingError, "Insufficient training"):
            train_baseline_models(self.dataset()[:MINIMUM_ROWS - 1])

    def test_rejects_invalid_target_values(self) -> None:
        rows = self.dataset()
        for row in rows:
            row["retention_ratio"] = "not-a-number"

        with self.assertRaisesRegex(ModelTrainingError, "valid target"):
            train_baseline_models(rows)


if __name__ == "__main__":
    unittest.main()
