"""Small explicit public-origin crawler and portable offline text index."""
import ipaddress
import json
import os
import re
import socket
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from urllib.parse import urljoin, urlsplit, urlunsplit

from moxyshell.services import ai_create, ai_revise, ai_suggest, web_info as web
from moxyshell.services.workspace_scope import WorkspaceScope
from moxyshell.ui.safe_text import safe_terminal_text

MAX_PAGES = 20
MAX_LINKS = 200
MAX_INDEX = 2 * 1024 * 1024
MAX_CONNECT_ATTEMPTS = 4
MAX_REDIRECTS = 3


# Conservative crawler-only exclusions, including special-purpose ranges
# whose classification differs between supported Python patch versions.
_SPECIAL_NETWORKS = tuple(map(ipaddress.ip_network, (
    "192.0.0.0/24", "64:ff9b::/96", "64:ff9b:1::/48",
    "2001::/23", "2002::/16", "3fff::/20", "5f00::/16",
)))


def _validated_endpoint(record, port):
    try:
        family, kind, proto, _, sockaddr = record
        if kind != socket.SOCK_STREAM or proto not in (0, socket.IPPROTO_TCP):
            raise ValueError
        if not isinstance(sockaddr, tuple) or not isinstance(sockaddr[0], str):
            raise ValueError
        addr = ipaddress.ip_address(sockaddr[0])
        if family == socket.AF_INET and addr.version == 4 and len(sockaddr) == 2:
            endpoint = (str(addr), port)
        elif (family == socket.AF_INET6 and addr.version == 6
              and len(sockaddr) == 4 and sockaddr[2:] == (0, 0)):
            endpoint = (str(addr), port, 0, 0)
        else:
            raise ValueError
        if (sockaddr[1] != port
                or not addr.is_global or addr.is_multicast or addr.is_reserved
                or getattr(addr, "is_site_local", False)
                or getattr(addr, "ipv4_mapped", None) is not None
                or getattr(addr, "scope_id", None) is not None
                or any(addr in network for network in _SPECIAL_NETWORKS)):
            raise ValueError
    except (TypeError, ValueError, IndexError):
        raise web.WebError("Crawler requires public unicast IP addresses") from None
    return family, endpoint


def _public_connect(address, timeout, source_address=None):
    host, port = address
    deadline = time.monotonic() + timeout
    records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    candidates = []
    # Validate the complete DNS answer before connecting to ANY address.
    for record in records:
        candidate = _validated_endpoint(record, port)
        if len(candidates) < MAX_CONNECT_ATTEMPTS and candidate not in candidates:
            candidates.append(candidate)
    if not candidates:
        raise web.WebError("Crawler found no public address")
    # Alternate addresses share a single bounded connect budget.
    last_error = None
    for i, (family, endpoint) in enumerate(candidates):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Crawler connection budget exceeded") from None
        attempt_timeout = remaining / min(2, len(candidates) - i)
        sock = None
        connected = False
        try:
            # Connect with the validated family and canonical numeric endpoint,
            # without a second getaddrinfo call through create_connection.
            sock = socket.socket(family, socket.SOCK_STREAM, socket.IPPROTO_TCP)
            sock.settimeout(attempt_timeout)
            if source_address is not None:
                sock.bind(source_address)
            sock.connect(endpoint)
            connected = True
            return sock
        except OSError as error:
            last_error = error
        finally:
            if sock is not None and not connected:
                sock.close()
    raise last_error


def _url(url):
    host, port, target = web._https(url)
    parts = urlsplit(url)
    if port != 443 or parts.query or "?" in url or "%" in target:
        raise web.WebError("Crawler supports direct HTTPS port 443 paths without queries or percent escapes")
    if any(part in (".", "..") for part in parts.path.split("/")):
        raise web.WebError("Crawler does not accept dot path segments")
    return urlunsplit(("https", parts.netloc.lower(), parts.path or "/", "", ""))


def cli_url(value):
    # Convenience for the explicit web-crawl command, not general URL parsing.
    if isinstance(value, str) and "://" not in value:
        if not re.match(r"[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z0-9][A-Za-z0-9.-]*(?:/|$)", value):
            raise web.WebError("Enter a public hostname or a full HTTPS URL")
        value = "https://" + value
    _url(value)
    return value


def _get(url, timeout, accept, *, report_redirect=False):
    host, port, target = web._https(url)
    return web._request("https", host, port, target, timeout=timeout,
                        accept=accept, connect=_public_connect, report_redirect=report_redirect)


def _redirect_target(current, location, origin):
    # Reject ambiguous references before urljoin can normalize them.
    if (not web._valid_location(location) or location.startswith("//")
            or any(char in location for char in "?#%")):
        raise web.WebError("Unsupported crawler redirect Location")
    try:
        reference = urlsplit(location)
        if reference.scheme and (reference.scheme != "https" or not reference.netloc):
            raise ValueError
        if any(part in (".", "..") for part in reference.path.split("/")):
            raise ValueError
        target = _url(urljoin(current, location))
    except (ValueError, web.WebError):
        raise web.WebError("Unsupported crawler redirect destination") from None
    if "https://" + urlsplit(target).netloc != origin:
        raise web.WebError("Crawler redirect outside the selected HTTPS origin refused")
    return target


def _fetch_page(url, origin, allowed, timeout):
    deadline = time.monotonic() + timeout
    current = url
    visited = {current}
    remaining = timeout
    for hop in range(MAX_REDIRECTS + 1):
        try:
            media, raw = _get(current, remaining, "text/html, text/plain", report_redirect=True)
            return current, media, raw
        except web.WebRedirect as redirect:
            if hop == MAX_REDIRECTS:
                raise web.WebError("Crawler redirect hop limit exceeded") from None
            target = _redirect_target(current, redirect.location, origin)
            if target in visited:
                raise web.WebError("Crawler redirect loop refused") from None
            if not allowed(target):
                raise web.WebError("Crawler redirect destination disallowed by robots.txt") from None
            if deadline - time.monotonic() < 2:
                raise web.WebError("Crawler redirect time budget exceeded") from None
            # Keep the per-request crawl delay, including redirected requests.
            time.sleep(1)
            remaining = deadline - time.monotonic()
            if remaining < 1:
                raise web.WebError("Crawler redirect time budget exceeded") from None
            visited.add(target)
            current = target
    raise web.WebError("Crawler redirect hop limit exceeded")


def _robots(origin, timeout):
    # Conservative literal-prefix subset of RFC 9309 group selection.
    _, raw = _get(origin + "/robots.txt", timeout, "text/plain")
    groups = []
    agents, directives = [], []
    for line in raw.removeprefix("\ufeff").splitlines():
        key, sep, value = line.split("#", 1)[0].partition(":")
        if not sep:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if not re.fullmatch(r"\*|[A-Za-z0-9_-]+", value):
                raise web.WebError("Unsupported robots.txt user-agent declaration; crawl refused")
            if directives:
                groups.append((agents, directives))
                agents, directives = [], []
            agents.append(value.lower())
        elif agents and key in ("allow", "disallow", "crawl-delay", "request-rate"):
            directives.append((key, value))
    if agents:
        groups.append((agents, directives))

    # Use the actual User-Agent product token, not a different crawler identity.
    # Combine duplicate matching groups; wildcard is only the fallback.
    selected = [rules for names, rules in groups if "moxyshell" in names]
    if not selected:
        selected = [rules for names, rules in groups if "*" in names]
    denied = []
    for rules in selected:
        for key, value in rules:
            if key in ("crawl-delay", "request-rate"):
                raise web.WebError("Custom robots.txt rate rules are not supported; crawl refused")
            if not value:
                continue
            if (not value.startswith("/") or any(c in value for c in "*$%")
                    or any(not 33 <= ord(c) <= 126 for c in value)):
                raise web.WebError("Complex robots.txt path rules are not supported; crawl refused")
            if key == "disallow":
                denied.append(value)

    # Deliberately conservative: an Allow never overrides a matching Disallow.
    return lambda url: not any(urlsplit(url).path.startswith(path) for path in denied)


class _Links(web._HTMLText):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag == "a" and not self.hidden and len(self.links) < MAX_LINKS:
            attr = dict(attrs)
            href = attr.get("href")
            if href and href.isprintable() and len(href) <= 4096 and "nofollow" not in (attr.get("rel") or "").lower().split():
                self.links.append(href)


def crawl(seed, *, max_pages=5, depth=1, timeout=15, diagnostics=None):
    if type(max_pages) is not int or not 1 <= max_pages <= MAX_PAGES:
        raise web.WebError("Crawl page budget must be 1–20")
    if type(depth) is not int or not 0 <= depth <= 2:
        raise web.WebError("Crawl depth must be 0–2")
    if type(timeout) not in (int, float) or not 1 <= timeout <= 30:
        raise web.WebError("Crawl request timeout must be 1–30 seconds")
    seed = _url(seed)
    origin = "https://" + urlsplit(seed).netloc
    allowed = _robots(origin, timeout)
    if not allowed(seed):
        raise web.WebError("Selected seed is disallowed by the applicable MOXYSHELL robots.txt policy; no index created")
    queue = deque([(seed, 0)])
    seen = {seed}
    pages = []
    indexed = set()
    attempted = failed = blocked = 0
    while queue and attempted < max_pages:
        url, level = queue.popleft()
        if url in indexed:
            continue
        if not allowed(url):
            blocked += 1
            continue
        attempted += 1
        time.sleep(1)
        try:
            final_url, media, raw = _fetch_page(url, origin, allowed, timeout)
            content, truncated = web._extract(media, raw)
        except web.WebError as error:
            if url == seed:
                raise
            failed += 1
            if diagnostics is not None:
                diagnostics.append((url, str(error)))
            continue
        if final_url in indexed:
            continue
        indexed.add(final_url)
        pages.append({"url": final_url, "text": content, "truncated": truncated})
        if level < depth and media == "text/html":
            parser = _Links()
            parser.feed(raw)
            parser.close()
            for href in parser.links:
                if len(seen) >= MAX_LINKS:
                    break
                try:
                    candidate = _url(urljoin(final_url, href.split("#", 1)[0]))
                except (web.WebError, ValueError):
                    continue
                if urlsplit(candidate).netloc != urlsplit(seed).netloc or candidate in seen or candidate in indexed:
                    continue
                seen.add(candidate)
                queue.append((candidate, level + 1))
    if not pages:
        raise web.WebError("No readable pages allowed by crawl policy")
    return {"schema_version": 1, "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "pages": pages}, (attempted, failed, blocked)


def _destination(output):
    path = Path(output)
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.json", path.name, re.ASCII)
            or PureWindowsPath(path.name).is_reserved()):
        raise web.WebError("Use a simple .json index filename")
    return WorkspaceScope.prepare(path.parent), path.name


def build(seed, output, **options):
    scope, name = _destination(output)
    return _build(seed, scope, name, **options)


def _build(seed, scope, name, **options):
    path = scope.revalidate() / name
    if path.exists() or path.is_symlink():
        raise web.WebError("Index destination already exists; no overwrite permitted")
    diagnostics = []
    data, counts = crawl(seed, diagnostics=diagnostics, **options)
    payload = json.dumps(data, ensure_ascii=True, indent=2).encode("ascii")
    if len(payload) > MAX_INDEX:
        raise web.WebError("Index exceeds 2 MiB")
    directory = scope.revalidate()
    try:
        if os.name == "posix" and os.open in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW"):
            fd = ai_create._posix_create(scope, name)
        else:
            fd = os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        with os.fdopen(fd, "wb") as file:
            file.write(payload)
    except OSError:
        raise web.WebError("Could not create new index; a partial new file may remain") from None
    details = "".join(
        f"\nFailed page: {ascii(url)} - {safe_terminal_text(reason, single_line=True)}"
        for url, reason in diagnostics)
    return (f"Indexed {len(data['pages'])} pages locally; attempted {counts[0]}, "
            f"failed {counts[1]}, blocked {counts[2]} (encountered within budget).\n"
            f"New index: {ascii(str(directory / name))}\nNo AI requests; index contains untrusted excerpts." + details)


def search(index, query, *, limit=5):
    scope, name = _destination(index)
    return _search(scope, name, query, limit=limit)


def _search(scope, name, query, *, limit=5):
    terms = _query_terms(query, limit)
    parsed, pages, _ = _read_index(scope, name)
    results = _rank_pages(pages, terms)
    return ("MOXYSHELL LOCAL WEB SEARCH \u2014 unverified cached excerpts\n"
            f"Indexed at: {parsed.isoformat()}\n" + _render_matches(results, terms, limit))


def _query_terms(query, limit):
    query = web._query(query)
    if type(limit) is not int or not 1 <= limit <= web.MAX_RESULTS:
        raise web.WebError("Search result limit must be 1-10")
    terms = set(re.findall(r"\w+", query.casefold()))
    if not terms:
        raise web.WebError("Local search requires at least one word or number")
    return terms


def _read_index(scope, name):
    path = scope.revalidate() / name
    try:
        identity = ai_revise._identity(path.lstat())
    except FileNotFoundError:
        raise web.WebError("Local web index does not exist; complete a successful crawl first") from None
    except OSError:
        raise web.WebError("Could not inspect local web index") from None
    try:
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "rb") as file:
            before = ai_revise._handle_state(os.fstat(file.fileno()))
            if before[0] != identity or not 0 < before[1] <= MAX_INDEX:
                raise web.WebError("Invalid or oversized index file")
            payload = file.read(MAX_INDEX + 1)
            if len(payload) != before[1] or ai_revise._handle_state(os.fstat(file.fileno())) != before:
                raise web.WebError("Index changed during reading")
        scope.revalidate()
        if ai_revise._identity(path.lstat()) != identity:
            raise web.WebError("Index changed during reading")
        data = json.loads(payload, object_pairs_hook=ai_suggest._unique_object)
        if type(data["schema_version"]) is not int or data["schema_version"] != 1:
            raise ValueError
        timestamp = data["retrieved_utc"]
        if not isinstance(timestamp, str) or len(timestamp) > 64:
            raise ValueError
        parsed = datetime.fromisoformat(timestamp)
        if parsed.utcoffset() != timezone.utc.utcoffset(None):
            raise ValueError
        pages = data["pages"]
        if not isinstance(pages, list) or len(pages) > MAX_PAGES:
            raise ValueError
        for page in pages:
            if (not isinstance(page, dict) or not isinstance(page["text"], str)
                    or not 0 < len(page["text"]) <= web.MAX_TEXT or type(page["truncated"]) is not bool):
                raise ValueError
            _url(page["url"])
    except (OSError, UnicodeError, ValueError, KeyError, TypeError, RecursionError):
        raise web.WebError("Invalid local web index") from None
    return parsed, pages, len(payload)


def _rank_pages(pages, terms):
    results = []
    for page in pages:
        text = web._clean(page["text"])
        # Keep only the offsets of matching words, rather than every match
        # object in the page. Fold each word once, including non-matches.
        matched = []
        coverage = set()
        for match in re.finditer(r"\w+", text):
            word = match.group().casefold()
            if word in terms:
                matched.append(match.start())
                coverage.add(word)
        if not coverage:
            continue
        # Coverage outranks repetition; only full-word matches count.
        # Evaluate bounded windows around each matching word, preferring
        # greater term coverage and substantive context over navigation labels.
        best = None
        previous_left = None
        for offset in matched:
            left = max(0, offset - 180)
            # The earliest matches may share the same window; ties keep
            # the first window, so do not score identical slices repeatedly.
            if left == previous_left:
                continue
            previous_left = left
            right = min(len(text), left + 480)
            window = text[left:right]
            window_terms = set(re.findall(r"\w+", window.casefold()))
            quality = (len(terms & window_terms), min(len(window_terms), 40))
            if best is None or quality > best[0]:
                best = quality, ("…" if left else "") + window + ("…" if right < len(text) else "")
                # This score cannot be exceeded; a later tie cannot replace
                # the first best window. The full-page count is already known.
                if quality == (len(terms), 40):
                    break
        results.append((len(coverage), min(len(matched), 20), page["url"], best[1], page["truncated"]))
    results.sort(key=lambda row: (-row[0], -row[1], row[2]))
    return results


def _render_matches(results, terms, limit):
    return ("\n".join(f"{ascii(url)} \u2014 {coverage}/{len(terms)} query terms{' (truncated source)' if truncated else ''}\n  "
                      f"{safe_terminal_text(snippet, single_line=True)}"
                      for coverage, _, url, snippet, truncated in results[:limit]) or "No matching pages.")
