from __future__ import annotations

from dataclasses import dataclass

import requests

from .web_search import SearchResult, format_results, search_web


@dataclass
class NewsConfig:
    api_key: str = ""
    region: str = "es-ES"
    language: str = "es"


def _region_to_newsapi(region: str) -> tuple[str, str]:
    """Mapea región tipo es-ES a (country, language) para NewsAPI."""
    region = (region or "es-ES").strip()
    lang = region.split("-")[0].lower() if "-" in region else region.lower()
    country = region.split("-")[1].lower() if "-" in region else ""
    # NewsAPI top-headlines country solo admite códigos concretos; fallback seguro.
    allowed_countries = {
        "ae","ar","at","au","be","bg","br","ca","ch","cn","co","cu","cz","de","eg",
        "fr","gb","gr","hk","hu","id","ie","il","in","it","jp","kr","lt","lv","ma",
        "mx","my","ng","nl","no","nz","ph","pl","pt","ro","rs","ru","sa","se","sg",
        "si","sk","th","tr","tw","ua","us","ve","za",
    }
    if country not in allowed_countries:
        country = "us" if lang == "en" else "mx" if lang == "es" else ""
    if len(lang) != 2:
        lang = "es"
    return country, lang


def search_news(query: str, *, api_key: str, region: str = "es-ES", max_results: int = 6) -> list[SearchResult]:
    """Consulta noticias usando NewsAPI. Devuelve [] si no hay API key o falla."""
    api_key = (api_key or "").strip()
    if not api_key:
        return []

    country, language = _region_to_newsapi(region)
    headers = {"User-Agent": "Eylan/1.0"}
    timeout = 10

    # 1) Intentar /everything con la consulta (mejor para temas específicos como educación).
    try:
        params = {
            "q": query,
            "language": language,
            "sortBy": "publishedAt",
            "pageSize": max(1, min(max_results, 20)),
            "apiKey": api_key,
        }
        resp = requests.get("https://newsapi.org/v2/everything", params=params, headers=headers, timeout=timeout)
        if resp.ok:
            data = resp.json()
            articles = data.get("articles") or []
            results = _articles_to_results(articles, max_results)
            if results:
                return results
    except Exception:
        pass

    # 2) Fallback: top-headlines por país/categoría cuando la consulta es general.
    try:
        params = {
            "pageSize": max(1, min(max_results, 20)),
            "apiKey": api_key,
        }
        if country:
            params["country"] = country
        # Si la query parece categoría/tema, usar q; si no, al menos traer titulares.
        if query:
            params["q"] = query
        resp = requests.get("https://newsapi.org/v2/top-headlines", params=params, headers=headers, timeout=timeout)
        if resp.ok:
            data = resp.json()
            articles = data.get("articles") or []
            results = _articles_to_results(articles, max_results)
            if results:
                return results
    except Exception:
        pass

    return []


def _articles_to_results(articles: list[dict], max_results: int) -> list[SearchResult]:
    out: list[SearchResult] = []
    seen: set[str] = set()
    for a in articles:
        title = (a.get("title") or "").strip()
        url = (a.get("url") or "").strip()
        desc = (a.get("description") or "").strip()
        source = ((a.get("source") or {}).get("name") or "").strip()
        published = (a.get("publishedAt") or "").strip()
        if not title or title == "[Removed]" or not url or url in seen:
            continue
        seen.add(url)
        snippet_parts = [p for p in [source, published[:10] if published else "", desc] if p]
        snippet = " | ".join(snippet_parts) if snippet_parts else desc
        out.append(SearchResult(title=title, url=url, snippet=snippet))
        if len(out) >= max_results:
            break
    return out


def get_education_news(*, api_key: str = "", region: str = "es-ES") -> str:
    query = "educación OR escuela OR universidad OR docentes"
    results = search_news(query, api_key=api_key, region=region, max_results=6)

    # Fallback al buscador web si no hay API key o la API no devolvió resultados.
    if not results:
        results = search_web("noticias actuales sobre educación hoy", max_results=6)

    if not results:
        return "No pude obtener noticias de educación en este momento, señor."
    return "Noticias actuales sobre educación, señor:\n\n" + format_results(results)
