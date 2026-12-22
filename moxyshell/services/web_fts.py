"""Bounded, offline corpus search over validated managed JSON snapshots.

The FTS5 table is derived in memory. The portable JSON files remain the only
persistent data. Exact keyword ranking remains the same with or without FTS5.
"""
import re
try:
    import sqlite3
except ImportError:  # Optional standard-library extension on custom builds.
    sqlite3 = None

from moxyshell.services import web_crawl as crawl, web_info as web
from moxyshell.ui.safe_text import safe_terminal_text

MAX_INDEXES = 128
MAX_CORPUS_BYTES = 64 * 1024 * 1024
MAX_CORPUS_PAGES = MAX_INDEXES * crawl.MAX_PAGES


def _encoded_token(word):
    # Encode exact casefolded Python words to ASCII single tokens, avoiding
    # FTS query syntax interpretation and tokenizer/Unicode-version drift.
    return "t" + word.encode("utf-8", errors="surrogatepass").hex()


def _tokens(text):
    return " ".join(sorted({_encoded_token(match.group().casefold())
                            for match in re.finditer(r"\w+", web._clean(text))}))


def _fts_candidates(pages, terms):
    """Return candidate IDs or None for the exact Python fallback."""
    if sqlite3 is None:
        return None
    conn = None
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE page_terms USING fts5(tokens, tokenize='ascii')")
        conn.executemany("INSERT INTO page_terms(rowid,tokens) VALUES(?,?)",
                         ((i + 1, _tokens(page["text"])) for i, page in enumerate(pages)))
        expression = " OR ".join('"' + _encoded_token(term) + '"' for term in sorted(terms))
        return {row[0] - 1 for row in conn.execute(
            "SELECT rowid FROM page_terms WHERE page_terms MATCH ?", (expression,))}
    except sqlite3.Error:
        # FTS5 is optional in Python builds. The same validated source corpus
        # is still searchable, without a network request or extra dependency.
        return None
    finally:
        if conn is not None:
            conn.close()


def search(scope, names, terms, *, limit):
    if len(names) > MAX_INDEXES:
        raise web.WebError("Too many managed indexes; search the latest index or select --index")
    deduplicated = {}
    consumed = 0
    count = 0
    for name in names:
        try:
            timestamp, pages, size = crawl._read_index(scope, name)
        except web.WebError as error:
            raise web.WebError(f"Managed index {ascii(name)} could not be searched: {error}") from None
        consumed += size
        count += len(pages)
        if consumed > MAX_CORPUS_BYTES or count > MAX_CORPUS_PAGES:
            raise web.WebError("Managed corpus exceeds the search resource budget; select --index")
        for page in pages:
            url = crawl._url(page["url"])
            previous = deduplicated.get(url)
            # Equal retrieval timestamps use the filename as a stable tie-break.
            # If both timestamps coincide, the UUID suffix cannot prove chronology.
            if previous is None or (timestamp, name) > previous[0]:
                deduplicated[url] = ((timestamp, name), {**page, "url": url})
    pages = [record[1] for record in deduplicated.values()]
    candidates = _fts_candidates(pages, terms)
    if candidates is None:
        selected = pages
        engine = "exact Python fallback"
    else:
        selected = [page for i, page in enumerate(pages) if i in candidates]
        engine = "SQLite FTS5 candidate filter"
    results = crawl._rank_pages(selected, terms)
    lines = ["MOXYSHELL MULTI-INDEX SEARCH - unverified cached excerpts",
             f"Indexes: {len(names)} | Unique pages: {len(pages)} | Engine: {engine}"]
    if not results:
        lines.append("No matching pages.")
    for coverage, _, url, snippet, truncated in results[:limit]:
        timestamp = deduplicated[url][0][0]
        flag = " (truncated source)" if truncated else ""
        lines.extend((f"{ascii(url)} - {coverage}/{len(terms)} query terms{flag}",
                      f"  Indexed at: {timestamp.isoformat()}",
                      f"  {safe_terminal_text(snippet, single_line=True)}"))
    return "\n".join(lines)
