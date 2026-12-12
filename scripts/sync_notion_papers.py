"""Copy rows of the Notion table "연구·논문" into data/publications.json.

Only rows with "홈페이지 게시" checked are published. The 단계 column decides
where a row goes on the Publications tab:
    투고·심사 중, 수정 중   -> review  Under review
    게재 확정               -> review  Under review, marked "accepted", until the
                                       article shows up in Journal articles
                                       (from ORCID or by hand); then it is dropped
    초고 작성, 교수 검토    -> wip     Work in progress
    아이디어, 보류          -> not published
Rows whose 구분 is 외부원고 are never published here.

Columns used: 문서 이름 (title), 저자 표기 (author line as shown on the site),
학회지 (journal), 구분 (SSCI/SCIE/Scopus/KCI).
Every review/wip entry in publications.json is replaced by these rows. Journal
articles, books, talks and the rest are never touched.

Needs the NOTION_TOKEN secret (a Notion integration that has access to the table).
"""
import json
import os
import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DB_ID = os.environ.get("NOTION_PAPERS_DB", "2f57432452618016a078d3adcae27358")
TOKEN = os.environ.get("NOTION_TOKEN", "")
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Notion-Version": "2022-06-28",
           "Content-Type": "application/json"}
TYPES = ("review", "wip")
STAGES = {"투고·심사 중": "review", "수정 중": "review", "게재 확정": "accepted",
          "초고 작성": "wip", "교수 검토": "wip"}


def text(prop) -> str:
    if not prop:
        return ""
    items = prop.get("title") or prop.get("rich_text") or []
    return "".join(t.get("plain_text", "") for t in items).strip()


def norm(s: str) -> str:
    return re.sub(r"[\W_]+", "", (s or "").lower())


def rows():
    url = f"https://api.notion.com/v1/databases/{DB_ID}/query"
    body = {"filter": {"property": "홈페이지 게시", "checkbox": {"equals": True}},
            "sorts": [{"timestamp": "created_time", "direction": "descending"}],
            "page_size": 100}
    while True:
        r = requests.post(url, headers=HEADERS, json=body, timeout=60)
        r.raise_for_status()
        data = r.json()
        yield from data["results"]
        if not data.get("has_more"):
            return
        body["start_cursor"] = data["next_cursor"]


def to_item(page, published: set) -> dict | None:
    p = page["properties"]
    stage = ((p.get("단계") or {}).get("status") or {}).get("name")
    index = ((p.get("구분") or {}).get("select") or {}).get("name") or ""
    kind = STAGES.get(stage)
    title = text(p.get("문서 이름"))
    if not kind or index == "외부원고" or not title:
        return None
    if kind == "accepted" and norm(title) in published:
        return None  # already listed under Journal articles
    venue = ", ".join(o["name"] for o in (p.get("학회지") or {}).get("multi_select", []))
    if kind == "accepted":
        venue = f"{venue} (accepted)" if venue else "Accepted"
    return {"type": "wip" if kind == "wip" else "review", "year": None,
            "authors": text(p.get("저자 표기")), "title": title,
            "venue": venue if kind != "wip" else "", "index": index,
            "notion_id": page["id"].replace("-", "")}


def main() -> int:
    if not TOKEN:
        print("NOTION_TOKEN is not set")
        return 1
    path = ROOT / "data/publications.json"
    pubs = json.loads(path.read_text(encoding="utf-8"))
    published = {norm(t) for p in pubs if p.get("type") in ("intl", "dom")
                 for t in (p.get("title"), p.get("title_en")) if t}
    pages = list(rows())
    if not pages:
        # An empty result almost always means the integration lost access to
        # the table; keep the site as it is rather than wiping the lists.
        print("no rows with 홈페이지 게시 found in Notion; nothing changed")
        return 1
    from_notion = [i for i in (to_item(pg, published) for pg in pages) if i]
    # Keep the order the site already shows; new rows go on top.
    shown = {norm(p.get("title")): n for n, p in enumerate(pubs) if p.get("type") in TYPES}
    from_notion.sort(key=lambda i: shown.get(norm(i["title"]), -1))
    kept = [p for p in pubs if p.get("type") not in TYPES]
    merged = kept + from_notion
    if merged == pubs:
        print("no change")
        return 0
    path.write_text(json.dumps(merged, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    n_rev = sum(i["type"] == "review" for i in from_notion)
    print(f"{n_rev} under review, {len(from_notion) - n_rev} work in progress from Notion")
    return 0


if __name__ == "__main__":
    sys.exit(main())
