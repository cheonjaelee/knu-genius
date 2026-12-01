"""Copy published rows of the Notion table "GENIUS Lab News" into data/news.json.

Rows with "Publish" checked are added or updated; a row that is unchecked or
deleted in Notion is removed from the site. News items that did not come from
Notion (the ones moved from the old Google Site) are never touched.
Photos are downloaded into images/news/ because Notion file links expire.

Needs the NOTION_TOKEN secret (a Notion integration that has access to the table).
"""
import hashlib
import io
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DB_ID = os.environ.get("NOTION_DB", "42874324526181459931f963655e7cb9")
TOKEN = os.environ.get("NOTION_TOKEN", "")
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Notion-Version": "2022-06-28",
           "Content-Type": "application/json"}
MAX_WIDTH = 1600


def text(prop) -> str:
    if not prop:
        return ""
    items = prop.get("title") or prop.get("rich_text") or []
    return "".join(t.get("plain_text", "") for t in items).strip()


def rows():
    url = f"https://api.notion.com/v1/databases/{DB_ID}/query"
    body = {"filter": {"property": "Publish", "checkbox": {"equals": True}}, "page_size": 100}
    while True:
        r = requests.post(url, headers=HEADERS, json=body, timeout=60)
        r.raise_for_status()
        data = r.json()
        yield from data["results"]
        if not data.get("has_more"):
            return
        body["start_cursor"] = data["next_cursor"]


def save_photo(src: str, name: str) -> None:
    out = ROOT / name
    if out.exists():
        return
    im = Image.open(io.BytesIO(requests.get(src, timeout=60).content)).convert("RGB")
    if im.width > MAX_WIDTH:
        im = im.resize((MAX_WIDTH, round(im.height * MAX_WIDTH / im.width)))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "JPEG", quality=82, optimize=True, progressive=True)


def to_item(page) -> dict | None:
    p = page["properties"]
    date = ((p.get("Date") or {}).get("date") or {}).get("start")
    title = text(p.get("Title (KO)"))
    if not date or not title:
        print("skipped (needs Date and Title (KO)):", page["url"])
        return None
    pid = page["id"].replace("-", "")
    images = []
    for n, f in enumerate((p.get("Photos") or {}).get("files", []), 1):
        src = (f.get("file") or f.get("external") or {}).get("url")
        if src:
            # Full page id: every page in one workspace starts with the same
            # 8 characters, so a short prefix made different rows overwrite
            # each other's photos. The file key changes when the photo itself
            # is replaced in Notion, so a new photo is downloaded again.
            key = hashlib.sha1(urlsplit(src).path.encode()).hexdigest()[:8]
            name = f"images/news/notion-{pid}-{n}-{key}.jpg"
            save_photo(src, name)
            images.append(name)
    summary = text(p.get("Summary (KO)"))
    return {
        "date": date[:10],
        "tag": ((p.get("Category") or {}).get("select") or {}).get("name") or "lab",
        "title": title,
        "summary": summary,
        "body": text(p.get("Body (KO)")) or summary,
        "title_en": text(p.get("Title (EN)")) or title,
        "text_en": text(p.get("Summary (EN)")),
        "people": [o["name"] for o in (p.get("People") or {}).get("multi_select", [])],
        "images": images,
        "link": (p.get("Link") or {}).get("url") or "",
        "notion_id": pid,
    }


def main() -> int:
    if not TOKEN:
        print("NOTION_TOKEN is not set")
        return 1
    path = ROOT / "data/news.json"
    news = json.loads(path.read_text(encoding="utf-8"))
    from_notion = [i for i in (to_item(pg) for pg in rows()) if i]
    kept = [n for n in news if not n.get("notion_id")]
    merged = sorted(kept + from_notion, key=lambda n: n["date"], reverse=True)
    # Remove Notion photos that no news item uses any more.
    used = {img for n in merged for img in n.get("images", [])}
    for f in (ROOT / "images/news").glob("notion-*.jpg"):
        if f"images/news/{f.name}" not in used:
            f.unlink()
            print("removed unused photo:", f.name)
    if merged == news:
        print("no change")
        return 0
    path.write_text(json.dumps(merged, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(from_notion)} item(s) from Notion, {len(merged)} in total")
    return 0


if __name__ == "__main__":
    sys.exit(main())
