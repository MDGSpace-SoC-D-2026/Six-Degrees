from typing import Optional
from urllib.parse import quote
import requests

WIKI_ACTION_API = "https://en.wikipedia.org/w/api.php"
WIKI_REST_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"

# Required by Wikimedia Foundation User-Agent policy
HEADERS = {
    "User-Agent": "SixDegreesGame/0.1 (https://github.com/MDGSpace-SoC-D-2026/Six-Degrees; gauravshivani37@gmail.com)"
}


def _filter_humans(titles: list[str]) -> list[str]:
    """Keep only Wikipedia titles whose Wikidata item is instance of human (Q5)."""
    if not titles:
        return []

    # Step 1: Map Wikipedia titles -> Wikidata Q-IDs
    params = {
        "action": "query",
        "titles": "|".join(titles),
        "prop": "pageprops",
        "ppprop": "wikibase_item",
        "redirects": "1",
        "format": "json",
    }
    resp = requests.get(WIKI_ACTION_API, params=params, headers=HEADERS, timeout=10)
    resp.raise_for_status()
    pages = resp.json().get("query", {}).get("pages", {})

    qid_to_title = {}
    for page in pages.values():
        qid = page.get("pageprops", {}).get("wikibase_item")
        title = page.get("title")
        if qid and title:
            qid_to_title[qid] = title

    if not qid_to_title:
        return []

    # Step 2: Check Wikidata claims for P31 == Q5 (human)
    wd_params = {
        "action": "wbgetentities",
        "ids": "|".join(qid_to_title.keys()),
        "props": "claims",
        "format": "json",
    }
    wd_resp = requests.get(WIKIDATA_API, params=wd_params, headers=HEADERS, timeout=10)
    wd_resp.raise_for_status()
    entities = wd_resp.json().get("entities", {})

    human_titles = set()
    for qid, entity in entities.items():
        p31_claims = entity.get("claims", {}).get("P31", [])
        for claim in p31_claims:
            target = (
                claim.get("mainsnak", {})
                .get("datavalue", {})
                .get("value", {})
                .get("id")
            )
            if target == "Q5":
                human_titles.add(qid_to_title[qid])
                break

    # Preserve original search ranking order
    return [t for t in titles if t in human_titles]


def search_people(query: str, limit: int = 5) -> list[str]:
    """Return top Wikipedia page titles matching a query, filtered to real people (Q5)."""
    params = {
        "action": "opensearch",
        "namespace": "0",
        "search": query.strip(),
        "limit": str(max(limit * 2, 10)),
        "redirects": "resolve",
        "format": "json",
    }
    resp = requests.get(WIKI_ACTION_API, params=params, headers=HEADERS, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    raw_titles = data[1] if len(data) > 1 else []
    return _filter_humans(raw_titles)[:limit]


def get_canonical_title(name: str) -> Optional[str]:
    """Resolve an alias or messy spelling (e.g. 'SRK') to its canonical Wikipedia person title."""
    matches = search_people(name, limit=1)
    return matches[0] if matches else None


def get_page_summary(title: str) -> Optional[dict]:
    """Fetch a clean summary card (canonical title, description, extract, thumbnail, URL)."""
    encoded = quote(title.strip().replace(" ", "_"))
    resp = requests.get(f"{WIKI_REST_SUMMARY}{encoded}", headers=HEADERS, timeout=10)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    data = resp.json()

    return {
        "title": data.get("title"),
        "description": data.get("description"),
        "extract": data.get("extract"),
        "thumbnail": data.get("thumbnail", {}).get("source"),
        "url": data.get("content_urls", {}).get("desktop", {}).get("page"),
    }


if __name__ == "__main__":
    import json

    print("--- Alias & Non-Human Filtering ---")
    for raw_name in ["SRK", "Jordan", "Virat K", "Cillian Murphy"]:
        matches = search_people(raw_name, limit=3)
        print(f"{raw_name!r} -> {matches}")

    print("\n--- Summary Card ---")
    summary = get_page_summary("Albert Einstein")
    print(json.dumps(summary, indent=2))
