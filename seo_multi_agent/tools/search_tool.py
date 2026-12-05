"""Bounded DDGS text and news search used only by the research agent."""

from __future__ import annotations

import asyncio
from typing import Any


class SearchError(RuntimeError):
    """Raised when web research cannot be completed."""


def _run_search(query: str, limit: int) -> list[dict[str, str]]:
    try:
        from ddgs import DDGS

        with DDGS(timeout=12) as ddgs:
            text_results = list(ddgs.text(query, max_results=limit))
            news_results = list(ddgs.news(f"{query} latest", max_results=limit))
    except Exception as exc:
        raise SearchError(f"Web search failed ({type(exc).__name__}).") from exc

    results: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for kind, entries in (("text", text_results), ("news", news_results)):
        for item in entries:
            url = str(item.get("href") or item.get("url") or "").strip()
            if not url.startswith(("https://", "http://")) or url in seen_urls:
                continue
            seen_urls.add(url)
            results.append(
                {
                    "kind": kind,
                    "title": str(item.get("title") or "Untitled result")[:300],
                    "url": url[:2000],
                    "summary": str(
                        item.get("body") or item.get("snippet") or item.get("excerpt") or ""
                    )[:1500],
                    "date": str(item.get("date") or item.get("published") or "")[:100],
                }
            )
    if not results:
        raise SearchError("Web search returned no usable results.")
    return results[: limit * 2]


async def search_topic(topic: str, max_results: int = 5) -> list[dict[str, str]]:
    """Search text and news for an untrusted topic string, with a bounded timeout."""
    if not topic.strip():
        raise SearchError("Search topic must not be empty.")
    bounded_results = max(1, min(int(max_results), 5))
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(_run_search, topic.strip()[:500], bounded_results),
            timeout=18,
        )
    except asyncio.TimeoutError as exc:
        raise SearchError("Web search timed out.") from exc


async def search_tool(topic: str) -> str:
    """AutoGen tool entrypoint; returns bounded source data as JSON."""
    import json

    results = await search_topic(topic)
    return json.dumps(results, ensure_ascii=False)

