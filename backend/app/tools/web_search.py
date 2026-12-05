"""Outil de recherche web optionnel (Tavily) pour l'agent Research."""
import httpx

from app.config import settings

TAVILY_SEARCH_URL = "https://api.tavily.com/search"


def search_web(query: str, max_results: int = 5) -> list[dict]:
    """Interroge Tavily si TAVILY_API_KEY est configure ; sinon retourne une liste vide."""
    api_key = (settings.tavily_api_key or "").strip()
    clean_query = (query or "").strip()
    if not api_key or not clean_query:
        return []

    try:
        response = httpx.post(
            TAVILY_SEARCH_URL,
            json={
                "api_key": api_key,
                "query": clean_query,
                "search_depth": "basic",
                "max_results": max_results,
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError):
        return []

    results = []
    for item in data.get("results", []):
        results.append({
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "content": (item.get("content") or "")[:500],
        })
    return results
