import tempfile
import unittest
from pathlib import Path

from src.visualization.plots import generate_visualizations


class VisualizationTests(unittest.TestCase):
    def dataset(self) -> list[dict[str, str]]:
        rows = []
        for index in range(30):
            age = 1 + index % 8
            mileage = 8000 + index * 1500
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
                    "retention_ratio": str(
                        0.82 - age * 0.025 - mileage / 1_000_000
                    ),
                }
            )
        return rows

    def test_generates_three_visualization_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            artifacts = generate_visualizations(
                self.dataset(),
                Path(temporary_directory),
            )

            for key in (
                "metrics",
                "predicted_vs_actual",
                "feature_importance",
            ):
                self.assertTrue(Path(artifacts[key]).is_file())


if __name__ == "__main__":
    unittest.main()
