"""Step 1. Read the official listing pages and download every crime statistics PDF."""

import csv
import html
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LISTING = "https://www.police.gov.bd/en/january_2020?page={}"
FIRST_YEAR = 2021
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def fetch(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def parse_rows(page):
    pattern = re.compile(
        r"<td>\s*(Crime Statistics[^<]*?)\s*</td>\s*<td>[^<]*</td>\s*"
        r"<td>\s*(\d{2}-\d{2}-\d{4})\s*</td>.*?href=\"([^\"]+\.pdf)\"",
        re.S,
    )
    return [tuple(" ".join(html.unescape(x).split()) for x in m) for m in pattern.findall(page)]


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") + ".pdf"


def download(row):
    title, uploaded, url = row
    target = RAW / slug(title)
    if not target.exists():
        body = fetch(url)
        if not body.startswith(b"%PDF"):
            raise ValueError(f"{title}: the server did not return a PDF")
        target.write_bytes(body)
    return title, uploaded, target.name, url


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    rows = []
    for number in range(1, 20):
        found = parse_rows(fetch(LISTING.format(number)).decode("utf-8", "replace"))
        if not found:
            break
        rows += [row for row in found if int(row[0].rstrip(")")[-4:]) >= FIRST_YEAR]
    # Four at a time keeps the load on the public server low.
    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(download, rows))
    with open(RAW / "sources.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["title", "uploaded", "file", "url"])
        writer.writerows(done)
    print(f"{len(done)} files listed in {RAW / 'sources.csv'}")


if __name__ == "__main__":
    main()
