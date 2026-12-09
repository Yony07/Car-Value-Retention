"""Shared command line and CSV handling for vehicle detail pages."""

import argparse
import csv
import re
import time
from datetime import date
from pathlib import Path
from urllib.request import urlopen

from .cars_com import COLUMNS


def number(value, suffix=""):
    match = re.fullmatch(r"\$?(\d[\d,]*(?:\.\d+)?)" + suffix, str(value).strip(), re.I)
    return match.group(1).replace(",", "") if match else ""


def run(source, parse_page, identify_url):
    parser = argparse.ArgumentParser(description=f"Import {source} vehicle detail pages.")
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--html-dir", type=Path, help="Directory of saved vehicle detail pages")
    inputs.add_argument("--urls", type=Path, help="File with one vehicle detail URL per line")
    parser.add_argument("--authorized", action="store_true", help="Confirm permission for live collection")
    parser.add_argument("--collection-date", required=True, type=date.fromisoformat)
    parser.add_argument("--output", type=Path, default=Path(f"data/raw/{source}.csv"))
    args = parser.parse_args()

    rows = {}
    skipped = 0
    try:
        if args.urls:
            if not args.authorized:
                parser.error("Live collection requires site permission and --authorized.")
            urls = list(dict.fromkeys(args.urls.read_text(encoding="utf-8").split()))
            if any(not identify_url(url) for url in urls):
                parser.error("Every URL must be an HTTPS vehicle detail page for this source.")
            pages = live_pages(urls)
        else:
            paths = sorted(args.html_dir.glob("*.htm*"))
            pages = ((path.read_text(encoding="utf-8"), "") for path in paths if path.is_file())

        for html, url in pages:
            row = parse_page(html, url)
            if row is None:
                skipped += 1
                continue
            row.update(source=source, collection_date=args.collection_date)
            rows[row["listing_id"]] = row

        if not rows:
            parser.error(f"No usable listings found ({skipped} pages skipped). CSV was preserved.")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows.values())
    except (OSError, ValueError) as error:
        parser.exit(1, f"{source} collection failed: {error}\n")
    print(f"Wrote {len(rows)} unique listings to {args.output}. Skipped {skipped} pages.")


def live_pages(urls):
    for index, url in enumerate(urls):
        if index:
            time.sleep(2)
        with urlopen(url, timeout=20) as response:
            yield response.read().decode("utf-8", errors="replace"), url
