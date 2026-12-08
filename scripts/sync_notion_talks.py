"""Copy published rows of the Notion table "발표·원고·공모전" into data/publications.json.

The Notion table is the source for four kinds of entry on the Publications tab,
chosen by its 구분 column (and 국제 for conference presentations):
    초청 강연              -> talk   Invited talks & seminars
    학회 발표 (국제 off)   -> dconf  Conference presentations (domestic)
    학회 발표 (국제 on)    -> iconf  Conference presentations (international)
    토론·좌장              -> disc   Discussant & session chair
Rows of other kinds (외부원고, 공모전) are never published here.
Every entry of these four types in publications.json is replaced by the rows
that have "홈페이지 게시" checked. Journal articles, books and the rest are never
touched (they come from scripts/update_publications.py or are edited by hand).

Needs the NOTION_TOKEN secret (a Notion integration that has access to the table).
"""
import json
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DB_ID = os.environ.get("NOTION_TALKS_DB", "430743245261814da097c46c53d1f80d")
TOKEN = os.environ.get("NOTION_TOKEN", "")
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Notion-Version": "2022-06-28",
           "Content-Type": "application/json"}
TYPES = ("talk", "dconf", "iconf", "disc")
KINDS = {"초청 강연": "talk", "학회 발표": "conf", "토론·좌장": "disc"}


def text(prop) -> str:
    if not prop:
        return ""
    items = prop.get("title") or prop.get("rich_text") or []
    return "".join(t.get("plain_text", "") for t in items).strip()


def rows():
    url = f"https://api.notion.com/v1/databases/{DB_ID}/query"
    body = {"filter": {"property": "홈페이지 게시", "checkbox": {"equals": True}},
            "sorts": [{"timestamp": "created_time", "direction": "ascending"}],
            "page_size": 100}
    while True:
        r = requests.post(url, headers=HEADERS, json=body, timeout=60)
        r.raise_for_status()
        data = r.json()
        yield from data["results"]
        if not data.get("has_more"):
            return
        body["start_cursor"] = data["next_cursor"]


def to_item(page) -> dict | None:
    p = page["properties"]
    kind = KINDS.get(((p.get("구분") or {}).get("select") or {}).get("name"))
    intl = bool((p.get("국제") or {}).get("checkbox"))
    if kind == "conf":
        kind = "iconf" if intl else "dconf"
    title = text(p.get("제목"))
    date = ((p.get("행사일") or {}).get("date") or {}).get("start")
    year = (p.get("연도") or {}).get("number") or (int(date[:4]) if date else None)
    if kind not in TYPES or not title or not year:
        print("skipped (needs 제목, 구분 and 연도 or 행사일):", page["url"])
        return None
    item = {"type": kind, "year": int(year)}
    if date:
        item["date"] = date[:10]
    item.update({"authors": text(p.get("저자 표기")), "title": title,
                 "venue": text(p.get("기관·행사")), "index": ""})
    if kind == "disc" or (intl and kind != "iconf"):
        item["intl"] = intl
    item["notion_id"] = page["id"].replace("-", "")
    return item


def main() -> int:
    if not TOKEN:
        print("NOTION_TOKEN is not set")
        return 1
    path = ROOT / "data/publications.json"
    pubs = json.loads(path.read_text(encoding="utf-8"))
    from_notion = [i for i in (to_item(pg) for pg in rows()) if i]
    if not from_notion:
        # An empty result almost always means the integration lost access to
        # the table; keep the site as it is rather than wiping the lists.
        print("no published rows found in Notion; nothing changed")
        return 1
    # Newest first. Within the same date/year, keep the order the site already
    # shows (new rows go on top), so a sync never reshuffles unchanged entries.
    shown = {(p.get("type"), p.get("title"), p.get("venue")): n for n, p in enumerate(pubs)}
    from_notion.sort(key=lambda i: shown.get((i["type"], i["title"], i["venue"]), -1))
    from_notion.sort(key=lambda i: (i.get("date") or str(i["year"])), reverse=True)
    kept = [p for p in pubs if p.get("type") not in TYPES]
    merged = kept + from_notion
    if merged == pubs:
        print("no change")
        return 0
    path.write_text(json.dumps(merged, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(from_notion)} talk/conference item(s) from Notion, {len(merged)} in total")
    return 0


if __name__ == "__main__":
    sys.exit(main())
