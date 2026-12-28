import os
import requests
from dotenv import load_dotenv

load_dotenv()

SERPER_URL = "https://google.serper.dev/search"

# Map each of the 4 types to keywords for a search query
TYPE_QUERIES = {
    "FAMILY": (
        '"{a}" "{b}" (spouse OR married OR wife OR husband OR father OR mother '
        'OR son OR daughter OR brother OR sister OR sibling OR cousin OR family)'
    ),
    "WORKED_TOGETHER": (
        '"{a}" "{b}" (collaborated OR "worked together" OR "co-starred" OR '
        '"co-authored" OR "co-wrote" OR "co-founded" OR directed OR produced)'
    ),
    "MENTOR_TEAM_OPPONENT": (
        '"{a}" "{b}" (mentor OR advisor OR student OR coach OR teammate OR '
        'bandmate OR opponent OR defeated OR rival OR championship OR match)'
    ),
    "EVENT": (
        '"{a}" "{b}" (met OR meeting OR conference OR summit OR ceremony OR '
        'event OR "red carpet" OR photo OR photographed OR panel OR interview)'
    ),
}


def search_connection(
    person_a: str,
    person_b: str,
    relation_type: str,
    num_results: int = 8,
) -> list[dict]:
    """Search Google via Serper for a specific type of connection between two people."""
    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
        raise ValueError("SERPER_API_KEY is not set. Add it to your .env file.")

    template = TYPE_QUERIES.get(relation_type)
    if not template:
        raise ValueError(f"Unknown relation_type: {relation_type}. Must be one of {list(TYPE_QUERIES)}")

    query = template.format(a=person_a, b=person_b)

    headers = {
        "X-API-KEY": api_key,
        "Content-Type": "application/json", #Pass api key and set expected input format as .json
    }
    payload = {
        "q": query,
        "num": num_results,
    }

    response = requests.post(SERPER_URL, headers=headers, json=payload, timeout=10)
    response.raise_for_status()
    data = response.json()

    results = []

    answer_box = data.get("answerBox")  #checking if we get snippet before the web results as they contain most of the facts
    if answer_box and (answer_box.get("snippet") or answer_box.get("answer")):
        results.append({
            "title": answer_box.get("title", "Answer Box"),
            "snippet": answer_box.get("snippet") or answer_box.get("answer", ""),
            "link": answer_box.get("link", ""),
        })

    for item in data.get("organic", []):#appending the result in normal format, cutting oit everything else that serper gives
        results.append({
            "title": item.get("title", ""),
            "snippet": item.get("snippet", ""),
            "link": item.get("link", ""),
        })

    return results


def format_snippets(results: list[dict]) -> str:
    """Format search results into clean text for the LLM """
    if not results:
        return "No search results found."

    lines = []
    for i, item in enumerate(results, start=1):
        lines.append(f"[{i}] {item['title']}\n{item['snippet']}\nSource: {item['link']}")
    return "\n\n".join(lines)


if __name__ == "__main__":  #only for testing
    test_results = search_connection("Albert Einstein", "Marie Curie", "EVENT")
    print(format_snippets(test_results))
