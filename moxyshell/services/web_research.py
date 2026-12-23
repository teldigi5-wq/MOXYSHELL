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


def _selection(value, size, *, offset=0):
    value = value.strip()
    if not value:
        return []
    if len(value) > 32 or not re.fullmatch(r"[1-9][0-9]?(?:[ ]*,[ ]*[1-9][0-9]?){0,2}", value):
        raise web.WebError("Choose up to three source numbers separated by commas")
    numbers = [int(item) for item in value.split(",")]
    if (len(numbers) > MAX_SOURCES or len(set(numbers)) != len(numbers)
            or any(not offset < i <= offset + size for i in numbers)):
        raise web.WebError("Choose distinct source numbers from the displayed list")
    return numbers


def _read(url, timeout):
    host, port, target = _endpoint(url)
    media, raw = web._request("https", host, port, target, accept="text/html, text/plain",
                              timeout=timeout, connect=crawl._public_connect)
    text, truncated = web._extract(media, raw)
    return web.Page(url, text, truncated)


def _collect(query, results, *, provider, timeout, ai_profile, offset, attempted):
    terms = crawl._query_terms(query, 5)
    eligible = []
    seen = set(attempted)
    for result in results[:web.MAX_RESULTS]:
        try:
            key = _endpoint(result.url)
        except web.WebError:
            continue
        if key not in seen:
            eligible.append(result)
            seen.add(key)
    print(f"MOXYSHELL WEB RESEARCH - {provider} - unverified candidates")
    if not eligible:
        print("No eligible direct HTTPS sources; no pages opened.")
        return 0, [], offset
    for number, result in enumerate(eligible, offset + 1):
        print(f"[{number}] {safe_terminal_text(result.title, single_line=True)}")
        print("    " + ascii(result.url))
        print("    " + safe_terminal_text(result.snippet, single_line=True))
    print("Only selected public sources will be contacted. No saved index or automatic link following.")
    if ai_profile is None:
        print("No AI request.")
    else:
        print("AI synthesis requires separate SEND approval after retrieval.")
    try:
        example = str(offset + 1) + ("," + str(offset + 2) if len(eligible) > 1 else "")
        numbers = _selection(input(f"Choose up to 3 sources (e.g. {example}; Enter cancels): "),
                             len(eligible), offset=offset)
    except EOFError:
        numbers = []
    if not numbers:
        print("Cancelled. No source pages opened in this round.")
        return 0, [], offset + len(eligible)
    print("MOXYSHELL RESEARCH EVIDENCE - unverified extracted text")
    successes = 0
    evidence = []
    for number in numbers:
        result = eligible[number - offset - 1]
        attempted.add(_endpoint(result.url))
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
    return (0 if successes else 1), evidence, offset + len(eligible)


def run(query, results, *, provider, timeout, ai_profile=None, ai_settings=None,
        follow_up_search=None, search_destination=None):
    attempted = set()
    status, evidence, offset = _collect(query, results, provider=provider, timeout=timeout,
                                       ai_profile=ai_profile, offset=0, attempted=attempted)
    if status or not evidence:
        return status
    if ai_profile is not None:
        from moxyshell.services import research_synthesis
        if follow_up_search is None:
            return research_synthesis.run(query, evidence, ai_profile, ai_settings)
        suggestion = research_synthesis.synthesize(query, evidence, ai_profile, ai_settings, follow_up=True)
        if suggestion is None:
            return 0
        if not suggestion or " ".join(suggestion.casefold().split()) == " ".join(query.casefold().split()):
            print("No additional distinct query proposed; research complete.")
            return 0
        print("MOXYSHELL FOLLOW-UP - untrusted AI query suggestion")
        print("Search destination: " + ascii(search_destination or provider))
        print("Exact query to send (escaped): " + ascii(suggestion))
        print("Review for sensitive information. Only one additional search is allowed.")
        try:
            approved = input("Type SEARCH to send this query: ") == "SEARCH"
        except EOFError:
            approved = False
        if not approved:
            print("Follow-up skipped. No additional search sent.")
            return 0
        status, extra, _ = _collect(suggestion, follow_up_search(suggestion), provider=provider,
                                    timeout=timeout, ai_profile=ai_profile, offset=offset,
                                    attempted=attempted)
        if not extra:
            print("No additional evidence retrieved; the initial answer remains above.")
            return status
        return research_synthesis.run(query, evidence + extra, ai_profile, ai_settings)
    return 0
