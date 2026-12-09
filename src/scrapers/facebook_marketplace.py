"""Extract Facebook Marketplace vehicle detail pages into the raw listing CSV."""

import argparse
import csv
import json
import re
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from .cars_com import COLUMNS, StructuredData, objects, scalar


class MarketplaceData(StructuredData):
    def __init__(self):
        super().__init__()
        self.saved_url = ""
        self.viewer_depth = 0
        self.viewer_text = []

    def handle_comment(self, comment):
        match = re.fullmatch(r"\s*saved from url=\(\d+\)(\S+)\s*", comment)
        if match:
            self.saved_url = match[1]

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "div":
            if self.viewer_depth or attributes.get("aria-label") == "Marketplace Listing Viewer":
                self.viewer_depth += 1
        if tag == "script" and attributes.get("type") in {
            "application/json", "application/ld+json"
        }:
            self.current = []


    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag == "div" and self.viewer_depth:
            self.viewer_depth -= 1

    def handle_data(self, data):
        super().handle_data(data)
        if self.viewer_depth and self.current is None and data.strip():
            self.viewer_text.append(data.strip())


def item_id(url):
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.netloc in {"facebook.com", "www.facebook.com"}:
        match = re.fullmatch(r"/marketplace/item/([0-9]+)/?", parts.path)
        if match:
            return match.group(1)
    return ""


def numeric(value, pattern):
    if isinstance(value, dict):
        value = value.get("amount", value.get("text", value.get("value", "")))
    match = re.fullmatch(pattern, str(value or "").strip(), re.IGNORECASE)
    if match:
        return match.group(1).replace(",", "")
    return ""


def listing_row(html, collection_date, url=""):
    parser = MarketplaceData()
    parser.feed(html)
    expected_id = item_id(url or parser.saved_url)
    if expected_id:
        rendered = rendered_listing(parser.viewer_text, expected_id, collection_date)
        if rendered:
            return rendered
    for block in parser.blocks:
        try:
            document = json.loads(block)
        except json.JSONDecodeError:
            continue
        for item in objects(document):
            title = scalar(item.get("marketplace_listing_title") or item.get("name"))
            match = re.fullmatch(r"((?:19|20)[0-9]{2})\s+(\S+)\s+(.+)", str(title))
            model_year, make, model = match.groups() if match else ("", "", "")
            listing_url = scalar(item.get("marketplace_listing_url") or item.get("url"))
            identifier = item_id(str(listing_url))
            if not identifier and item.get("marketplace_listing_title"):
                identifier = str(item.get("id", ""))
            if not identifier.isdecimal() or (expected_id and identifier != expected_id):
                continue

            offers = item.get("offers")
            offer_price = offers.get("price") if isinstance(offers, dict) else None
            price = numeric(item.get("listing_price") or offer_price, r"\$?([0-9][0-9,]*(?:\.[0-9]+)?)")
            odometer = item.get("mileage") or item.get("mileageFromOdometer")
            unit = ""
            if isinstance(odometer, dict):
                unit = str(odometer.get("unitCode") or odometer.get("unitText") or "").lower()
                odometer = odometer.get("value") or odometer.get("text")
            mileage = numeric(odometer, r"([0-9][0-9,]*)(?:\s*(?:mi|miles|km))?")
            if mileage and (unit in {"km", "kmt", "kilometers", "kilometres"} or
                            str(odometer).strip().lower().endswith("km")):
                mileage = str(round(int(mileage) / 1.609344))

            description = item.get("redacted_description") or item.get("description")
            if isinstance(description, dict):
                description = description.get("text")
            row = {
                "source": "facebook_marketplace",
                "listing_id": identifier,
                "listing_price": price,
                "make": scalar(item.get("make") or item.get("brand")) or make,
                "model": scalar(item.get("model")) or model,
                "model_year": scalar(item.get("year") or item.get("vehicleModelDate")) or model_year,
                "trim": scalar(item.get("trim") or item.get("vehicleConfiguration")),
                "mileage": mileage,
                "description": scalar(description),
                "vin": scalar(item.get("vin") or item.get("vehicleIdentificationNumber")),
                "body_style": scalar(item.get("body_style") or item.get("bodyType")),
                "transmission": scalar(item.get("transmission") or item.get("vehicleTransmission")),
                "fuel_type": scalar(item.get("fuel_type") or item.get("fuelType")),
                "drivetrain": scalar(item.get("driveWheelConfiguration")),
                "exterior_color": scalar(item.get("exterior_color") or item.get("color")),
                "condition": scalar(item.get("condition") or item.get("itemCondition")),
                "listing_url": f"https://www.facebook.com/marketplace/item/{identifier}/",
                "collection_date": collection_date,
            }
            if all(row[field] for field in ("listing_price", "make", "model", "model_year", "mileage")):
                return row
    return None


def rendered_listing(parts, identifier, collection_date):
    if "About this vehicle" not in parts:
        return None
    about = parts.index("About this vehicle")
    if not about:
        return None
    title = re.fullmatch(r"((?:19|20)\d{2})\s+(\S+)\s+(.+)", parts[0])
    price = next((numeric(value[1:], r"([0-9,]+(?:\.[0-9]+)?)")
                  for value in parts[1:about] if re.fullmatch(r"\$[0-9,]+(?:\.[0-9]+)?", value)), "")
    details = parts[about + 1:]
    description = ""
    for heading in ("Seller's description", "Seller’s description"):
        if heading in details:
            index = details.index(heading)
            description = details[index + 1] if index + 1 < len(details) else ""
            details = details[:index]
            break

    row = {}
    for value in details:
        match = re.fullmatch(r"Driven ([\d,]+) (miles|km)", value, re.I)
        if match:
            distance = int(match[1].replace(",", ""))
            row["mileage"] = distance if match[2].lower() == "miles" else round(distance / 1.609344)
        elif value.startswith("Exterior color: "):
            row["exterior_color"] = value.removeprefix("Exterior color: ").split(" · ", 1)[0]
        elif value.startswith("Fuel type: "):
            row["fuel_type"] = value.removeprefix("Fuel type: ")
        elif value.endswith(" transmission"):
            row["transmission"] = value.removesuffix(" transmission")
        elif value.endswith(" condition"):
            row["condition"] = value.removesuffix(" condition")
    if not title or not price or "mileage" not in row:
        return None
    location = ""
    if "in" in parts[:about]:
        location = parts[parts.index("in") + 1]
    row.update(
        source="facebook_marketplace",
        listing_id=identifier,
        listing_price=price,
        model_year=title[1],
        make=title[2],
        model=title[3],
        description=description,
        location=location,
        listing_url=f"https://www.facebook.com/marketplace/item/{identifier}/",
        collection_date=collection_date,
    )
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--html-dir", type=Path, help="Directory of saved Marketplace item pages")
    inputs.add_argument("--urls", type=Path, help="Text file with one Marketplace item URL per line")
    parser.add_argument("--authorized", action="store_true", help="Confirm Meta permits live collection")
    parser.add_argument("--collection-date", required=True, type=date.fromisoformat)
    parser.add_argument("--output", type=Path, default=Path("data/raw/facebook_marketplace.csv"))
    args = parser.parse_args()

    rows = {}
    skipped = 0
    try:
        if args.urls:
            if not args.authorized:
                parser.error("Live collection requires Meta's permission and --authorized.")
            urls = list(dict.fromkeys(args.urls.read_text(encoding="utf-8").split()))
            if any(not item_id(url) for url in urls):
                parser.error("Every URL must be an HTTPS Facebook Marketplace item URL.")
            for index, url in enumerate(urls):
                if index:
                    time.sleep(2)
                with urlopen(url, timeout=20) as response:
                    html = response.read().decode("utf-8", errors="replace")
                row = listing_row(html, args.collection_date, url)
                if row:
                    rows[row["listing_id"]] = row
                else:
                    skipped += 1
        else:
            for page in sorted(args.html_dir.glob("*.html")):
                row = listing_row(page.read_text(encoding="utf-8"), args.collection_date)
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
    except (OSError, ValueError) as error:
        parser.exit(1, f"Facebook Marketplace collection failed: {error}\n")

    print(f"Wrote {len(rows)} unique listings to {args.output}. Skipped {skipped} pages.")


if __name__ == "__main__":
    main()
