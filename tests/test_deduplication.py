import unittest

from src.preprocessing.deduplication import (
    deduplicate_listings,
    normalize_vin,
)


class ListingDeduplicationTests(unittest.TestCase):
    def row(
        self,
        *,
        listing_id: str = "listing-1",
        source: str = "source-a",
        vin: str = "",
    ) -> dict:
        return {
            "source": source,
            "listing_id": listing_id,
            "listing_price": 24500.0,
            "make": "Toyota",
            "model": "Camry",
            "model_year": 2021,
            "trim": "LE",
            "mileage": 32000.0,
            "description": "One owner",
            "vin": vin,
        }

    def test_normalizes_valid_vin(self) -> None:
        vin = "1HGBH41JXMN109186"
        self.assertEqual(normalize_vin(" 1hgb-h41jxmn109186 "), vin)

    def test_deduplicates_across_sources_by_vin(self) -> None:
        vin = "1HGBH41JXMN109186"
        rows = [
            self.row(source="source-a", listing_id="a-1", vin=vin),
            self.row(source="source-b", listing_id="b-1", vin=vin),
        ]

        unique, report = deduplicate_listings(rows)

        self.assertEqual(len(unique), 1)
        self.assertEqual(unique[0]["source"], "source-a")
        self.assertEqual(report.duplicate_reasons["duplicate_vin"], 1)

    def test_deduplicates_missing_vin_by_source_and_listing_id(self) -> None:
        rows = [
            self.row(source="source-a", listing_id="shared-id"),
            self.row(source="source-a", listing_id="shared-id"),
        ]

        unique, report = deduplicate_listings(rows)

        self.assertEqual(len(unique), 1)
        self.assertEqual(
            report.duplicate_reasons["duplicate_source_listing_id"],
            1,
        )

    def test_allows_same_listing_id_on_different_sources(self) -> None:
        rows = [
            self.row(source="source-a", listing_id="shared-id"),
            self.row(source="source-b", listing_id="shared-id"),
        ]

        unique, report = deduplicate_listings(rows)

        self.assertEqual(len(unique), 2)
        self.assertEqual(report.duplicate_rows, 0)

    def test_invalid_vin_uses_listing_identity_fallback(self) -> None:
        rows = [
            self.row(listing_id="a-1", vin="placeholder"),
            self.row(listing_id="a-1", vin="unknown"),
        ]

        unique, report = deduplicate_listings(rows)

        self.assertEqual(len(unique), 1)
        self.assertEqual(
            report.duplicate_reasons["duplicate_source_listing_id"],
            1,
        )

    def test_missing_listing_id_is_rejected_from_output(self) -> None:
        row = self.row(listing_id="")

        unique, report = deduplicate_listings([row])

        self.assertEqual(unique, [])
        self.assertEqual(report.duplicate_reasons["missing_listing_id"], 1)


if __name__ == "__main__":
    unittest.main()
