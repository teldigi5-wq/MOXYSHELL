"""User-reviewed multi-source evidence collection, with no AI or persistence."""
import re
from urllib.parse import urlsplit

from moxyshell.services import web_crawl as crawl, web_info as web
from moxyshell.ui.safe_text import safe_terminal_text

MAX_SOURCES = 3


def _endpoint(url):
    host, port, target = web._https(url)
    if port != 443 or "?" in url or urlsplit(url).query:
        raise web.WebError("Research sources require direct HTTPS port 443 and no URL query")
    return host, port, target


def _selection(value, size):
    value = value.strip()
    if not value:
        return []
    if len(value) > 32 or not re.fullmatch(r"[1-9][0-9]?(?:[ ]*,[ ]*[1-9][0-9]?){0,2}", value):
        raise web.WebError("Choose up to three source numbers separated by commas")
    numbers = [int(item) for item in value.split(",")]
    if len(numbers) > MAX_SOURCES or len(set(numbers)) != len(numbers) or any(i > size for i in numbers):
        raise web.WebError("Choose distinct source numbers from the displayed list")
    return numbers


def _read(url, timeout):
    host, port, target = _endpoint(url)
    media, raw = web._request("https", host, port, target, accept="text/html, text/plain",
                              timeout=timeout, connect=crawl._public_connect)
    text, truncated = web._extract(media, raw)
    return web.Page(url, text, truncated)


def run(query, results, *, provider, timeout, ai_profile=None, ai_settings=None):
    terms = crawl._query_terms(query, 5)
    eligible = []
    seen = set()
    for result in results[:web.MAX_RESULTS]:
        try:
            _endpoint(result.url)
        except web.WebError:
            continue
        if result.url not in seen:
            eligible.append(result)
            seen.add(result.url)
    print(f"MOXYSHELL WEB RESEARCH - {provider} - unverified candidates")
    if not eligible:
        print("No eligible direct HTTPS sources; no pages opened.")
        return 0
    for number, result in enumerate(eligible, 1):
        print(f"[{number}] {safe_terminal_text(result.title, single_line=True)}")
        print("    " + ascii(result.url))
        print("    " + safe_terminal_text(result.snippet, single_line=True))
    print("Only selected public sources will be contacted. No saved index or automatic link following.")
    if ai_profile is None:
        print("No AI request.")
    else:
        print("AI synthesis requires separate SEND approval after retrieval.")
    try:
        numbers = _selection(input("Choose up to 3 sources (e.g. 1,2; Enter cancels): "), len(eligible))
    except EOFError:
        numbers = []
    if not numbers:
        print("Cancelled. No source pages opened.")
        return 0
    print("MOXYSHELL RESEARCH EVIDENCE - unverified extracted text")
    successes = 0
    evidence = []
    for number in numbers:
        result = eligible[number - 1]
        print(f"[{number}] {safe_terminal_text(result.title, single_line=True)}")
        print("Source: " + ascii(result.url))
        try:
            page = _read(result.url, timeout)
        except web.WebError as error:
            print("Unavailable: " + safe_terminal_text(str(error), single_line=True))
            continue
        ranked = crawl._rank_pages([{"url": page.url, "text": page.text,
                                      "truncated": page.truncated}], terms)
        if ranked:
            coverage, _, _, snippet, _ = ranked[0]
            excerpt = safe_terminal_text(snippet, single_line=True)
            print(f"Matched {coverage}/{len(terms)} query terms: " + excerpt)
        else:
            excerpt = safe_terminal_text(page.text[:480], single_line=True)
            print("No exact query-term match in excerpt; opening text: " + excerpt)
        if page.truncated:
            print("Source extraction was truncated.")
        evidence.append((number, page.url, excerpt, page.truncated))
        successes += 1
    print(f"Retrieved {successes}/{len(numbers)} selected sources. Excerpts are not verified answers.")
    if not successes:
        return 1
    if ai_profile is not None:
        from moxyshell.services import research_synthesis
        return research_synthesis.run(query, evidence, ai_profile, ai_settings)
    return 0
