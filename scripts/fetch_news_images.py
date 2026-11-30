"""Download the news photos from the old Google Sites page into images/news/.

The photos appear on https://sites.google.com/view/knu-genius/news in the same
order as the items in data/news.json. Each item lists the file names it expects
in its "images" field. This script collects the photos in page order, checks
that the count matches, and saves each one as a resized JPEG.

Run once (GitHub Actions: "Fetch news photos"), or locally:
    pip install requests beautifulsoup4 pillow
    python scripts/fetch_news_images.py
"""
import io
import json
import re
import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
NEWS_URL = "https://sites.google.com/view/knu-genius/news"
DATE_RE = re.compile(r"(\d{4})\. (\d{1,2})\. (\d{1,2})")
MAX_WIDTH = 1600


def page_images(html: str) -> list[str]:
    """Image URLs that belong to a single news section, in page order.

    Header images come first and sit in a block that holds every date on the
    page; those leading images are skipped.
    """
    soup = BeautifulSoup(html, "html.parser")
    urls, started = [], False
    for img in soup.find_all("img"):
        src = img.get("src") or ""
        if "sitesv-images" not in src and "googleusercontent" not in src:
            continue
        node, dates = img.parent, set()
        while node is not None and node.name != "body":
            dates = set(DATE_RE.findall(node.get_text(" ")))
            if dates:
                break
            node = node.parent
        if len(dates) > 2 and not started:
            continue  # site header and logo above the first news item
        started = True
        urls.append(re.sub(r"=w\d+.*$", "", src))
    return urls


def main() -> int:
    news = json.loads((ROOT / "data/news.json").read_text(encoding="utf-8"))
    targets = [name for item in news for name in item.get("images", [])]

    html = requests.get(NEWS_URL, timeout=60).text
    urls = page_images(html)
    print(f"found {len(urls)} photos on the page, expected {len(targets)}")
    if len(urls) != len(targets):
        print("Counts differ: the page changed. Check the mapping before saving.")
        return 1

    for url, name in zip(urls, targets):
        out = ROOT / name
        if out.exists():
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        data = requests.get(f"{url}=w{MAX_WIDTH}", timeout=60).content
        im = Image.open(io.BytesIO(data)).convert("RGB")
        if im.width > MAX_WIDTH:
            im = im.resize((MAX_WIDTH, round(im.height * MAX_WIDTH / im.width)))
        im.save(out, "JPEG", quality=82, optimize=True, progressive=True)
        print("saved", name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
