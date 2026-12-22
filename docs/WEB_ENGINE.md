# Native web engine (M4.3a, unreleased)

MOXYSHELL can retrieve real public text with no search API or model. It can
also query a separately running SearXNG instance; this is a distinct feature.
A stopped search instance does not prevent a direct crawl.

## Usage

In an existing trusted local directory, choose a new index filename:

```powershell
python -m moxyshell web-crawl "https://www.python.org/" --output python-index.json --max-pages 5 --depth 1
python -m moxyshell search-local "Python documentation" --index python-index.json
```

This example depends on the site's current robots policy and response
format; a refusal is expected if it cannot be crawled under the limits.
Use a public site you are authorized to crawl. A new index filename is
required for each run. No overwrite or index merge is performed.

## Implemented

- Standard library only; no API account, Docker, inference or browser.
- Explicit direct HTTPS origin, port 443 only, ASCII paths without query,
  fragment or percent escapes. Discovered fragment identifiers are removed.
  The origin is not expanded to domains, aliases or subdomains.
- Resolve and check public unicast addresses before each connection, then
  connect to a validated numeric address with hostname TLS verification.
  Up to four distinct validated addresses share the TCP connection budget;
  no automatic retry of HTTP responses is performed.
- Content GETs may follow up to three redirects (301, 302, 303, 307, 308) on
  the exact selected HTTPS origin with the same conservative path policy.
  Each hop is independently robots-checked, public-IP validated, TLS verified
  and delayed by one second. All hops share the page timeout budget (best
  effort), final URLs identify indexed pages and resolve relative links.
  Malformed, cross-origin, looped, blocked or over-budget redirects are refused.
  Robots.txt, direct web-read and search requests still refuse redirects.
- Fetch robots.txt before crawling; refuse if unavailable, non-text, oversized
  or containing unsupported wildcard, encoded path or rate directives in the
  applicable group. Case-insensitive MOXYSHELL groups are combined; wildcard
  groups are used only if no MOXYSHELL group exists. Rules for other agents
  do not block this crawler. Within applicable groups, simple disallow
  prefixes win even over more specific Allow rules (conservative subset,
  not full RFC 9309 matching). A denied seed is reported before content
  retrieval; a missing index is reported separately from an invalid index.
- At most 20 attempted content pages, depth 0–2, 200 seen links, one-second
  pause before each content request, per-request timeout 1–30 seconds.
  Socket and transfer limits are best effort; DNS can block and there is no
  hard overall process deadline. Redirect hops do not consume additional attempted
  page slots; at most 80 content requests plus robots.txt. Duplicate final URLs
  are indexed once; a refused redirect is a failed page, not a blocked queue entry.
- Partial crawls report failed page URLs and bounded transport/extraction error
  reasons without discarding successfully retrieved pages.
- HTML excerpts exclude common semantic navigation, header, footer, aside and
  form regions and recover from some malformed hidden nesting; link discovery
  remains separate. This heuristic may omit useful text in those regions and
  cannot identify all site-specific boilerplate.
- UTF-8/ASCII text and HTML only, 512 KiB per response, 6000 characters per
  excerpt. No JavaScript rendering, file downloads, form submissions, cookie
  sessions or authentication. Anchor rel=nofollow is respected; full page
  indexing directives, site terms and complete robots standards support
  are not implemented; check permission independently.
- New portable JSON index (max 2 MiB) with source URLs, UTC retrieval timestamp
  and excerpts/truncation indicators. No implicit global cache. Local query
  ranks pages by full-word query-term coverage followed by capped occurrence
  counts, displays coverage and up to 10 bounded contextual previews. It is not semantic or full-web search.
- Explicit local file selection, ordinary file checks and exclusive create.
  Interrupted writes may leave an incomplete new index. File checks do not
  eliminate concurrent filesystem races. Index content is untrusted and
  unencrypted; do not crawl sensitive URLs or share indexes without review.
- No AI requests, shell execution, background crawling, automated link
  discovery outside the chosen origin or automatic upload of content.

## Next increments

M4.3b first increment: keyless English Wikipedia search via its official
API, plus improved offline relevance. Remaining work: optional general
search provider adapters, health checks and richer HTML extraction; consider
SQLite FTS for larger persistent indexes and provider quotas. M4.3c: explicit multi-source AI research with previews,
approval, source labels and citation validation. External services are
optional and their free-tier limits and availability may change.

## Acceptance

Deterministic regression tests, fresh package verification, Windows and
Ubuntu CI, live owner-permitted HTTPS crawl and offline search. macOS
validation remains manual opt-in under the existing runner policy.
No production uptime, comprehensive search or security guarantee is made.


## Wikipedia knowledge search (M4.3b)

```powershell
python -m moxyshell web-search "Python programming language" --provider wikipedia --limit 5
```

Uses the official English Wikipedia Action API at `en.wikipedia.org/w/api.php`
with project-identifying User-Agent and a single explicit search request;
no token or third-party search service is needed. The query is sent to
Wikimedia; do not submit sensitive data. Results are encyclopedia article
titles, source links and bounded extracted snippets. They are not independent
fact checks, live news coverage or global web search. Results are not
automatically opened or sent to AI; no automatic provider fallback.
Wikimedia usage and attribution terms apply to article content; see
[API documentation](https://www.mediawiki.org/wiki/API:Search) and
[API usage guidelines](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_API_Usage_Guidelines).
