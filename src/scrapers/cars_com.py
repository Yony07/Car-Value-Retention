"""Extract vehicle JSON-LD from Cars.com detail pages into the raw CSV schema."""

import argparse
import csv
import json
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen


COLUMNS = (
    "source listing_id listing_price make model model_year trim mileage description "
    "vin body_style transmission fuel_type drivetrain exterior_color condition "
    "location seller_type listing_url collection_date"
).split()


class StructuredData(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type") == "application/ld+json":
            self.current = []

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.current is not None:
            self.blocks.append("".join(self.current))
            self.current = None


def objects(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from objects(child)
    elif isinstance(value, list):
        for child in value:
            yield from objects(child)


def scalar(value):
    if isinstance(value, dict):
        return value.get("value") or value.get("name") or ""
    return value if isinstance(value, (str, int, float)) else ""


def listing_row(html, url="", collection_date=""):
    parser = StructuredData()
    parser.feed(html)
    for block in parser.blocks:
        try:
            document = json.loads(block)
        except json.JSONDecodeError:
            continue
        for car in objects(document):
            types = car.get("@type", [])
            if isinstance(types, str):
                types = [types]
            if not isinstance(types, list) or not any(
                str(kind).rsplit("/", 1)[-1] in {"Car", "Vehicle", "Product"}
                for kind in types
            ):
                continue

            offers = car.get("offers", {})
            if isinstance(offers, list):
                offers = next(
                    (offer for offer in offers if isinstance(offer, dict) and offer.get("price")),
                    {},
                )
            if not isinstance(offers, dict):
                offers = {}
            listing_url = url or scalar(car.get("url")) or scalar(offers.get("url"))
            path = urlsplit(str(listing_url)).path.rstrip("/")
            match = re.fullmatch(r"/vehicledetail/([^/]+)", path)
            vin = scalar(car.get("vehicleIdentificationNumber"))
            mileage = car.get("mileageFromOdometer")
            if isinstance(mileage, dict):
                unit = mileage.get("unitCode") or mileage.get("unitText")
                if str(unit).lower() in {"kmt", "km", "kilometers", "kilometres"}:
                    try:
                        mileage = round(float(scalar(mileage)) / 1.609344)
                    except ValueError:
                        mileage = ""
            row = {
                "source": "cars_com",
                "listing_id": match.group(1) if match else scalar(car.get("sku")) or vin,
                "listing_price": scalar(offers.get("price")),
                "make": scalar(car.get("manufacturer")) or scalar(car.get("brand")),
                "model": scalar(car.get("model")),
                "model_year": scalar(car.get("vehicleModelDate") or car.get("modelDate")),
                "trim": scalar(car.get("vehicleConfiguration")),
                "mileage": scalar(mileage),
                "description": scalar(car.get("description")),
                "vin": vin,
                "body_style": scalar(car.get("bodyType")),
                "transmission": scalar(car.get("vehicleTransmission")),
                "fuel_type": scalar(car.get("fuelType")),
                "drivetrain": scalar(car.get("driveWheelConfiguration")),
                "exterior_color": scalar(car.get("color")),
                "condition": scalar(car.get("itemCondition")),
                "listing_url": listing_url,
                "collection_date": collection_date,
            }
            required = ("listing_id", "listing_price", "make", "model", "model_year", "mileage")
            if all(row[field] != "" for field in required):
                return row
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--html-dir", type=Path, help="Directory of saved vehicle detail pages")
    inputs.add_argument("--urls", type=Path, help="Text file with one vehicle detail URL per line")
    parser.add_argument("--authorized", action="store_true", help="Confirm Cars.com permits live access")
    parser.add_argument("--collection-date", required=True, help="Original collection date (YYYY-MM-DD)")
    parser.add_argument("--output", type=Path, default=Path("data/raw/cars_com.csv"))
    args = parser.parse_args()

    rows = {}
    skipped = 0
    try:
        if args.urls:
            if not args.authorized:
                parser.error("Live requests require permission from Cars.com and --authorized.")
            urls = list(dict.fromkeys(args.urls.read_text(encoding="utf-8").split()))
            for index, url in enumerate(urls):
                parts = urlsplit(url)
                if (
                    parts.scheme != "https"
                    or parts.netloc not in {"cars.com", "www.cars.com"}
                    or not re.fullmatch(r"/vehicledetail/[^/]+/?", parts.path)
                ):
                    parser.error(f"Expected a Cars.com vehicle-detail URL: {url}")
                if index:
                    time.sleep(2)
                with urlopen(url, timeout=20) as response:
                    html = response.read().decode("utf-8", errors="replace")
                row = listing_row(html, url, args.collection_date)
                if row:
                    rows[row["listing_id"]] = row
                else:
                    skipped += 1
        else:
            for page in sorted(args.html_dir.glob("*.html")):
                row = listing_row(page.read_text(encoding="utf-8"), collection_date=args.collection_date)
                if row:
                    rows[row["listing_id"]] = row
                else:
                    skipped += 1

        if not rows:
            parser.error(f"No usable listings found ({skipped} pages skipped). CSV was preserved.")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows.values())
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"Cars.com collection failed: {error}\n")

    print(f"Wrote {len(rows)} unique listings to {args.output}; skipped {skipped} pages.")


if __name__ == "__main__":
    main()
