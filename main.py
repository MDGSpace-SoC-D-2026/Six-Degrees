from db import check_cache, save_verdict
from verify import evaluate_connection
from search import format_snippets, search_connection
from wiki import get_canonical_title

def verify_connection(person_a: str, person_b: str, relation_type: str) -> dict:
    person_a = get_canonical_title(person_a) or person_a
    person_b = get_canonical_title(person_b) or person_b
    # Tier 0: Check Neon PostgreSQL cache first
    cached = check_cache(person_a, person_b, relation_type)
    if cached:
        return cached

    # Tier 1: Serper search + Gemini Flash-Lite judge
    results = search_connection(person_a, person_b, relation_type)
    snippets = format_snippets(results)
    verdict = evaluate_connection(person_a, person_b, relation_type, snippets)
    verdict_dict = verdict.model_dump()

    # Save to Neon for future lookups
    save_verdict(person_a, person_b, verdict_dict)
    return {**verdict_dict, "source": "tier1"}


if __name__ == "__main__":
    import json

    a, b, r_type =  "SRK","Kajol", "WORKED_TOGETHER"
    result = verify_connection(a, b, r_type)
    print(json.dumps(result, indent=2))
