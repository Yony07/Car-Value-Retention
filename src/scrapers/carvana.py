"""Import Carvana vehicle detail pages from their structured vehicle data."""

import json
import re
from urllib.parse import urlsplit

from .cars_com import StructuredData, objects, scalar
from .vehicle_pages import number, run


def identify_url(url):
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.netloc in {"carvana.com", "www.carvana.com"}:
        match = re.fullmatch(r"/vehicle/(\d+)/?", parts.path)
        if match:
            return match.group(1)
    return ""


def parse_vehicle(html, url=""):
    page = StructuredData()
    page.feed(html)
    for block in page.blocks:
        try:
            document = json.loads(block)
        except json.JSONDecodeError:
            continue
        for item in objects(document):
            kinds = item.get("@type", [])
            if isinstance(kinds, str):
                kinds = [kinds]
            if not isinstance(kinds, list) or not {"Car", "Vehicle", "Product"}.intersection(kinds):
                continue
            offer = item.get("offers")
            if not isinstance(offer, dict) or offer.get("priceCurrency", "USD") != "USD":
                continue
            name = str(scalar(item.get("name")))
            title = re.fullmatch(r"(\d{4})\s+(.+)", name.strip())
            brand = str(scalar(item.get("brand") or item.get("manufacturer")))
            model = scalar(item.get("model"))
            if not model and title and brand and title[2].lower().startswith(brand.lower() + " "):
                model = title[2][len(brand):].strip()
            year = scalar(item.get("vehicleModelDate") or item.get("modelDate")) or (title[1] if title else "")
            odometer = item.get("mileageFromOdometer")
            mileage = number(scalar(odometer), r"(?:\s*(?:mi|miles))?")
            if mileage and isinstance(odometer, dict):
                if str(odometer.get("unitCode") or odometer.get("unitText") or "").lower() in {"km", "kmt", "kilometers", "kilometres"}:
                    mileage = str(round(float(mileage) / 1.609344))
            listing_url = url or scalar(item.get("url")) or scalar(offer.get("url"))
            listing_id = identify_url(str(listing_url)) or scalar(item.get("sku"))
            price = number(offer.get("price"))
            if not all((listing_id, price, brand, model, year, mileage)):
                continue
            return {
                "listing_id": str(listing_id),
                "listing_price": price,
                "make": brand,
                "model": model,
                "model_year": year,
                "trim": scalar(item.get("vehicleConfiguration")),
                "mileage": mileage,
                "description": scalar(item.get("description")),
                "vin": scalar(item.get("vehicleIdentificationNumber")),
                "body_style": scalar(item.get("bodyType")),
                "transmission": scalar(item.get("vehicleTransmission")),
                "fuel_type": scalar(item.get("fuelType")),
                "drivetrain": scalar(item.get("driveWheelConfiguration")),
                "exterior_color": scalar(item.get("color")),
                "condition": scalar(item.get("itemCondition")),
                "seller_type": "dealer",
                "listing_url": listing_url,
            }
    return None


if __name__ == "__main__":
    run("carvana", parse_vehicle, identify_url)
