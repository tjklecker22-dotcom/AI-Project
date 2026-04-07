"""DuckDuckGo image search — no API key required."""

def search_company_images(query: str, max_results: int = 4) -> list:
    """Returns list of {image, title, url} dicts."""
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.images(query, max_results=max_results, safesearch="moderate"))
        return [{"image": r.get("image",""), "title": r.get("title",""), "url": r.get("url","")}
                for r in results if r.get("image")]
    except Exception:
        return []


def get_company_logo(company_name: str) -> str | None:
    results = search_company_images(f"{company_name} company logo transparent white", max_results=3)
    return results[0]["image"] if results else None
