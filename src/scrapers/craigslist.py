"""Import Craigslist car and truck detail pages."""

import json
import re
from urllib.parse import urlsplit

from .cars_com import StructuredData, objects, scalar
from .vehicle_pages import number, run


class Posting(StructuredData):
    def __init__(self):
        super().__init__()
        self.url = ""
        self.fields = {}
        self.captures = []

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        attrs = dict(attrs)
        if tag == "script" and attrs.get("id") == "ld_posting_data":
            self.current = []
        if tag == "link" and attrs.get("rel") == "canonical":
            self.url = attrs.get("href", "")
        for capture in self.captures:
            if capture[0] == tag:
                capture[2] += 1
        classes = attrs.get("class", "").split()
        key = attrs.get("id")
        if not key:
            key = next((name for name in classes if name.startswith("auto_")
                        or name in {"price", "year", "makemodel", "breadcrumbs", "postinginfo"}), "")
        if key:
            self.captures.append([tag, key, 1, []])

    def handle_data(self, data):
        super().handle_data(data)
        for capture in self.captures:
            if data.strip():
                capture[3].append(data.strip())

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        for capture in self.captures[:]:
            if capture[0] == tag:
                capture[2] -= 1
                if not capture[2]:
                    _, key, _, parts = capture
                    self.fields.setdefault(key, []).extend(parts)
                    self.captures.remove(capture)

    def value(self, key):
        parts = self.fields.get(key, ())
        value = " ".join(parts)
        if key.startswith("auto_"):
            return re.sub(r"^[^:]+:\s*", "", value, count=1)
        return value


def identify_url(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.scheme == "https" and host.endswith(".craigslist.org"):
        match = re.search(r"/(?:cto|ctd)/d/.+/(\d+)\.html$", parts.path)
        if match:
            return match.group(1)
    return ""


def parse_posting(html, url=""):
    page = Posting()
    page.feed(html)
    listing_url = url or page.url
    post_id = identify_url(listing_url)
    if not post_id:
        match = re.search(r"post id:\s*(\d+)", page.value("postinginfo"), re.I)
        post_id = match.group(1) if match else ""
    price = number(page.value("price"))
    for block in page.blocks:
        if price:
            break
        try:
            document = json.loads(block)
        except json.JSONDecodeError:
            continue
        for item in objects(document):
            offer = item.get("offers")
            if isinstance(offer, dict):
                price = number(scalar(offer.get("price")))
                if price:
                    break

    year = page.value("year")
    make, _, model = page.value("makemodel").partition(" ")
    mileage = number(page.value("auto_miles"), r"(?:\s*(?:mi|miles))?")
    if not all((post_id, price, year, make, model, mileage)):
        return None
    category = urlsplit(listing_url).path
    return {
        "listing_id": post_id,
        "listing_price": price,
        "make": make,
        "model": model,
        "model_year": year,
        "mileage": mileage,
        "description": page.value("postingbody").removeprefix("QR Code Link to This Post").strip(),
        "vin": page.value("auto_vin"),
        "condition": page.value("auto_condition"),
        "transmission": page.value("auto_transmission"),
        "fuel_type": page.value("auto_fuel_type") or page.value("auto_fuel"),
        "drivetrain": page.value("auto_drive"),
        "exterior_color": page.value("auto_paint"),
        "body_style": page.value("auto_bodytype"),
        "seller_type": "dealer" if "/ctd/" in category else "owner" if "/cto/" in category else "",
        "listing_url": listing_url,
    }


if __name__ == "__main__":
    run("craigslist", parse_posting, identify_url)
