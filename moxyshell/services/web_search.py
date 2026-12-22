"""Explicit official public knowledge API, separate from general web search."""
import json
from urllib.parse import quote, urlencode

from moxyshell import __version__
from moxyshell.services import ai_suggest, web_info as web

WIKI_HOST = "en.wikipedia.org"
USER_AGENT = f"MOXYSHELL/{__version__} (https://github.com/teldigi5-wq/MOXYSHELL)"


def wikipedia(query, *, limit=5, timeout=30):
    query = web._query(query)
    if type(limit) is not int or not 1 <= limit <= web.MAX_RESULTS:
        raise web.WebError("Search result limit must be 1–10")
    target = "/w/api.php?" + urlencode({
        "action": "query", "list": "search", "srsearch": query,
        "srnamespace": 0, "srlimit": limit, "srprop": "snippet",
        "format": "json", "formatversion": 2,
    })
    _, raw = web._request("https", WIKI_HOST, 443, target,
                          accept="application/json", timeout=timeout, user_agent=USER_AGENT)
    try:
        data = json.loads(raw, object_pairs_hook=ai_suggest._unique_object)
        if not isinstance(data, dict) or "error" in data:
            raise ValueError
        items = data["query"]["search"]
        if not isinstance(items, list):
            raise ValueError
    except (ValueError, TypeError, KeyError, RecursionError):
        raise web.WebError("Wikipedia API returned an invalid or unsuccessful search response") from None
    results, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        pageid = item.get("pageid")
        if (type(pageid) is not int or pageid <= 0 or pageid in seen
                or type(item.get("ns")) is not int or item["ns"] != 0
                or not isinstance(title, str) or not 1 <= len(title) <= 255
                or not title.isprintable() or title in (".", "..")):
            continue
        url = "https://" + WIKI_HOST + "/wiki/" + quote(title.replace(" ", "_"), safe="")
        web._https(url)
        snippet = item.get("snippet", "")
        if isinstance(snippet, str):
            try:
                snippet, _ = web._extract("text/html", snippet)
            except web.WebError:
                snippet = ""
        else:
            snippet = ""
        seen.add(pageid)
        results.append(web.SearchResult(web._clean(title), url, web._clean(snippet)[:500]))
        if len(results) == limit:
            break
    return results
