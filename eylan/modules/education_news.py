from __future__ import annotations

from dataclasses import dataclass

import requests

from .web_search import SearchResult, format_results, search_web


@dataclass
class NewsConfig:
    api_key: str = ""
    region: str = "es-ES"
    language: str = "es"


def _region_to_gnews(region: str) -> tuple[str, str]:
    """Mapea región tipo es-ES a (lang, country) para GNews."""
    region = (region or "es-ES").strip().replace("_", "-")
    if "-" in region:
        lang, country = region.split("-", 1)
        lang = lang.lower().strip()
        country = country.lower().strip()
    else:
        lang = region.lower().strip()
        country = ""

    allowed_langs = {
        "ar", "zh", "nl", "en", "fr", "de", "el", "hi", "it", "ja",
        "ml", "mr", "no", "pt", "ro", "ru", "es", "sv", "ta", "te", "uk",
    }
    allowed_countries = {
        "au", "br", "ca", "cn", "eg", "fr", "de", "gr", "hk", "in",
        "ie", "il", "it", "jp", "nl", "no", "pk", "pe", "ph", "pt",
        "ro", "ru", "sg", "es", "se", "ch", "tw", "ua", "gb", "us",
    }

    if lang not in allowed_langs:
        lang = "es"
    if country not in allowed_countries:
        defaults = {
            "es": "es", "en": "us", "pt": "br", "fr": "fr", "de": "de",
            "it": "it", "nl": "nl", "ru": "ru", "ja": "jp", "zh": "cn",
            "ar": "eg", "hi": "in",
        }
        country = defaults.get(lang, "us")
    return lang, country


def search_news(query: str, *, api_key: str, region: str = "es-ES", max_results: int = 6) -> list[SearchResult]:
    """Consulta noticias usando GNews API. Devuelve [] si no hay API key o falla."""
    api_key = (api_key or "").strip()
    if not api_key:
        return []

    lang, country = _region_to_gnews(region)
    headers = {"User-Agent": "Eylan/1.0"}
    timeout = 10
    max_n = max(1, min(max_results, 10))  # GNews permite máximo 10

    # 1) /search para consultas específicas (mejor para temas como educación).
    try:
        params = {
            "q": query,
            "lang": lang,
            "country": country,
            "max": max_n,
            "sortby": "publishedAt",
            "apikey": api_key,
        }
        resp = requests.get("https://gnews.io/api/v4/search", params=params, headers=headers, timeout=timeout)
        if resp.ok:
            data = resp.json()
            articles = data.get("articles") or []
            results = _articles_to_results(articles, max_results)
            if results:
                return results
    except Exception:
        pass

    # 2) Fallback: top-headlines por país/idioma.
    try:
        params = {
            "lang": lang,
            "country": country,
            "max": max_n,
            "apikey": api_key,
        }
        resp = requests.get("https://gnews.io/api/v4/top-headlines", params=params, headers=headers, timeout=timeout)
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
