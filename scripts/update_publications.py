"""Find new publications by ORCID and add them to data/publications.json.

Sources: OpenAlex (works linked to the ORCID) and Crossref (DOIs that cite the
ORCID). A work is new when its DOI is not already in publications.json.
New works are added with "review": true so they stand out in the pull request;
check type, index (SSCI/SCIE/KCI) and authors, then merge.

    python scripts/update_publications.py
"""
import json
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
ORCID = "0000-0001-9149-2714"
MAILTO = "cheonjae.lee@kangwon.ac.kr"
KOREAN_HINTS = ("한국", "국토", "주거", "부동산", "지적", "Korea", "Korean")


def openalex():
    url = "https://api.openalex.org/works"
    params = {"filter": f"author.orcid:{ORCID}", "per_page": 200, "mailto": MAILTO}
    for w in requests.get(url, params=params, timeout=60).json().get("results", []):
        doi = (w.get("doi") or "").replace("https://doi.org/", "").lower()
        src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
        authors = ", ".join(a["author"]["display_name"] for a in w.get("authorships", []))
        yield {"doi": doi, "year": w.get("publication_year"), "title": w.get("title") or "",
               "venue": src, "authors": authors, "kind": w.get("type")}


def crossref():
    url = "https://api.crossref.org/works"
    params = {"filter": f"orcid:{ORCID}", "rows": 200, "mailto": MAILTO}
    items = requests.get(url, params=params, timeout=60).json().get("message", {}).get("items", [])
    for w in items:
        year = (w.get("issued", {}).get("date-parts") or [[None]])[0][0]
        authors = ", ".join(f"{a.get('family','')}, {a.get('given','')[:1]}." for a in w.get("author", []))
        yield {"doi": w.get("DOI", "").lower(), "year": year, "title": (w.get("title") or [""])[0],
               "venue": (w.get("container-title") or [""])[0], "authors": authors, "kind": w.get("type")}


def main() -> int:
    path = ROOT / "data/publications.json"
    pubs = json.loads(path.read_text(encoding="utf-8"))
    known = {p.get("doi", "").lower() for p in pubs if p.get("doi")}
    found = {}
    for source in (openalex, crossref):
        try:
            for w in source():
                if w["doi"] and w["doi"] not in known:
                    found.setdefault(w["doi"], w)
        except Exception as e:  # one source failing should not stop the other
            print(f"{source.__name__} failed: {e}")

    new = []
    for doi, w in found.items():
        if w["kind"] not in ("article", "journal-article", "book-chapter"):
            continue
        domestic = any(h in w["venue"] for h in KOREAN_HINTS)
        new.append({"type": "book" if w["kind"] == "book-chapter" else ("dom" if domestic else "intl"),
                    "year": w["year"], "authors": w["authors"], "title": w["title"],
                    "venue": w["venue"], "index": "KCI" if domestic else "",
                    "doi": doi, "review": True})
    if not new:
        print("no new publications")
        return 0
    print(f"{len(new)} new publication(s):")
    for n in new:
        print(" -", n["year"], n["title"])
    path.write_text(json.dumps(new + pubs, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
