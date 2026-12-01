from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


def search_web(query: str, max_results: int = 5) -> list[SearchResult]:
    try:
        try:
            from ddgs import DDGS  # type: ignore
        except Exception:
            from duckduckgo_search import DDGS  # type: ignore

        with DDGS() as ddgs:
            rows = list(ddgs.text(query, max_results=max_results, region="wt-wt", safesearch="moderate"))
        out = []
        for r in rows:
            out.append(SearchResult(title=r.get("title", ""), url=r.get("href", ""), snippet=r.get("body", "")))
        return out
    except Exception:
        return []


def format_results(results: list[SearchResult]) -> str:
    if not results:
        return "No encontré resultados en internet, señor."
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r.title}\n   {r.snippet}\n   {r.url}")
    return "\n\n".join(lines)
