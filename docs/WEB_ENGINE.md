# Native web engine (M4.3a, unreleased)

MOXYSHELL can retrieve real public text with no search API or model. It can
also query a separately running SearXNG instance; this is a distinct feature.
A stopped search instance does not prevent a direct crawl.

## Reviewed multi-source research

```powershell
python -m moxyshell web-research "Python virtual environments"
```

The interactive command searches Wikipedia by default, or a separately
configured SearXNG instance via `--endpoint`. It displays eligible and
unverified results; select one to three source numbers separated by
commas, or press Enter to cancel. Only the selected source pages are
retrieved, once each. Results retain the original displayed source IDs,
URLs, exact query-term coverage and relevant extracted snippets. Partial
failures are reported without losing successful sources; if all selected
sources fail the command exits nonzero.

By default this workflow is not an AI agent or an answer generator. It
does not send text to an AI endpoint, automatically
follow links, retry failed pages, or persist source content. Selected
pages require direct public HTTPS port 443, no query string or fragment,
validated numeric endpoints and normal hostname TLS verification.
Redirects and unsupported response types are refused. The existing
512 KiB transfer and 6,000-character extraction limits apply per page.
The timeout is 1-30 seconds per search or page request (socket and DNS
limits are best effort). Search provider queries leave the machine; the
provider's own privacy, cost, availability and rate limits apply.

Wikipedia is a knowledge search, not a whole-web search engine. For
general-web discovery, explicitly configure your trusted SearXNG
instance. Optional source-grounded synthesis uses an explicitly saved AI profile:

```powershell
python -m moxyshell web-research "Python virtual environments" --ai-profile local
```

Use `ai-profile list` to see saved profiles; configure a model first
using [native AI documentation](NATIVE_AI.md). The search provider
selection is independent of the AI profile. After retrieval the command
shows the exact escaped prompt, selected endpoint and model. Only typing
`SEND` sends one text-only request containing the question and the
already displayed excerpts (no separate URL metadata). Cancelling
leaves the evidence visible without an AI request. No AI request occurs
if all retrievals fail.

The response must be a bounded JSON object containing a list of claims
with nonempty, distinct valid source IDs and a limitations field. Missing, unknown or
ambiguous IDs, including IDs of failed sources, malformed responses and
truncated model output are rejected. The terminal renders numbered
references from the retrieved source URLs, not model-generated links.
Citation validation checks identifiers, not whether an excerpt actually
supports a claim. Answers remain unverified. Local models need a separately installed
and running inference service; cloud providers may charge or rate-limit
requests.

### Optional follow-up research

```powershell
python -m moxyshell web-research "Python virtual environments" --ai-profile local --follow-up
```

The initial synthesis can propose one short additional query to address a
gap or conflicting evidence. The model is instructed to prefer a concise
keyword phrase rather than a conversational question. An empty or repeated
query ends the session.
The terminal previews the untrusted suggested query and search destination;
only typing `SEARCH` sends it to the same configured provider. Check for
personal information or misleading instructions before approving. Type `EDIT`
to replace the proposed query once; the replacement is validated and previewed
again before a separate `SEARCH` confirmation. Enter cancels. Search diagnostics
distinguish an empty candidate list from filtering of duplicate, previously
attempted and ineligible URLs. Select up
to three additional sources, or press Enter to keep the initial answer. A
second `SEND` is required for synthesis of the original question and all
successfully retrieved, displayed evidence. Source IDs stay distinct across
rounds; previously attempted request targets are excluded from the second
candidate list. This does not consolidate all alternate URLs for a page.

The optional workflow is limited to two discovery requests, six attempted
source pages and two model requests, with existing per-request timeouts and
prompt limits. It never automatically opens links, retries, switches providers
or recursively generates more queries. The initial answer remains visible if
the follow-up is declined or fails. Query suggestions and claimed conflicts
are model judgments, not independent verification; sensitive data detection
is not guaranteed. Cloud requests may incur costs. Without `--follow-up`, the
existing single-round behavior is unchanged.

## Usage

The simple workflow uses a local managed directory and the latest managed index:

```powershell
python -m moxyshell web-crawl www.python.org
python -m moxyshell search-local "Python documentation"
```

A bare public hostname is interpreted as HTTPS, not downgraded to HTTP. The
first command creates a new timestamped, unique JSON file under
`~/.moxyshell/web-indexes`; it checks each managed directory component and
does not overwrite other files. The second command searches the newest
managed filename (UTC timestamp order), displays its path, and never contacts
the network or silently switches indexes. A missing or invalid index is an
actionable error. No query history, online result cache, automatic deletion,
or background crawling is enabled. The managed directory has a 128-index
storage cap and a 512-entry discovery budget; use explicit paths or remove
unneeded indexes yourself if full. Content is unencrypted and directory/file
checks do not eliminate concurrent filesystem races.

To search across managed snapshots instead of only the newest one:

```powershell
python -m moxyshell search-local "Python documentation" --all
```

This mode validates every selected snapshot, keeps the most recently retrieved
page per canonical URL, and reports the retrieval timestamp with each result.
Identical timestamps use the lexicographically greatest managed filename as a
stable tie-break. If the filename timestamps also coincide, the UUID suffix
is not evidence of creation order. Explicit index selection remains available.
It derives an in-memory SQLite FTS5 candidate table when available; unsupported
SQLite builds or SQLite errors fall back to equivalent exact keyword matching.
Ranking is unchanged. The local corpus is bounded to 128 indexes, 2,560 pages
and 64 MiB of JSON input, and an invalid snapshot fails the search explicitly.
No persistent SQLite cache or end-to-end speed improvement is claimed.

The ranking path stores only matching word positions, skips repeated
identical context windows, and stops after the earliest maximum possible
snippet score. Counts, exact Unicode case-folded matching, result order,
snippet text and tie rules remain unchanged. A deterministic reference
parity test covers sparse and dense results, Unicode and repeated words.

Local synthetic ranking-only measurements (Windows/Python 3.12, seven
alternating repetitions per workload after warm-up, compared with
`4859977`) found median sparse 400-page search 21.42 to 21.57 ms, dense
diverse 120-page search 115.64 to 108.00 ms and dense repetitive 120-page
search 199.09 to 181.20 ms. Exact result parity held in each run.
These exclude file loading, FTS5 construction, startup and network
latency; the sparse case is essentially unchanged. Validate against
larger real-world workloads before choosing a different index engine.

Advanced usage remains available in an existing trusted local directory:

```powershell
python -m moxyshell web-crawl "https://www.python.org/" --output python-index.json --max-pages 5 --depth 1
python -m moxyshell search-local "Python documentation" --index python-index.json
```

This example depends on the site's current robots policy and response
format; a refusal is expected if it cannot be crawled under the limits.
Use a public site you are authorized to crawl. Each run creates a new index; a filename is generated if --output is omitted.
No overwrite or index merge is performed.

## Implemented

- Standard library only; no API account, Docker, inference or browser.
- Explicit direct HTTPS origin, port 443 only, ASCII paths without query,
  fragment or percent escapes. Discovered fragment identifiers are removed.
  The origin is not expanded to domains, aliases or subdomains.
- Resolve and check public unicast addresses before each connection, then
  connect directly using the validated address family and canonical numeric
  endpoint with hostname TLS verification. Every DNS result must pass validation,
  even when it exceeds the connection attempt cap. Special-purpose and address
  translation ranges are conservatively excluded across Python versions.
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
- Explicit or managed local file selection, ordinary file checks and exclusive create.
  Interrupted writes may leave an incomplete new index. File checks do not
  eliminate concurrent filesystem races. Index content is untrusted and
  unencrypted; do not crawl sensitive URLs or share indexes without review.
- No AI requests, shell execution, background crawling, automated link
  discovery outside the chosen origin or automatic upload of content.

## Next increments

M4.3b first increment: keyless English Wikipedia search via its official
API, plus improved offline relevance. Remaining work: optional general
search provider adapters, health checks and richer HTML extraction; consider
persistent, reusable SQLite FTS indexes (the first in-memory multi-index
filter is implemented) and provider quotas. M4.3c: explicit multi-source AI research with previews,
approval, source labels and citation validation. External services are
optional and their free-tier limits and availability may change.

## Acceptance

Deterministic regression tests, fresh package verification, Windows and
Ubuntu CI, live owner-permitted HTTPS crawl and offline search. macOS
validation remains manual opt-in under the existing runner policy.
No production uptime, comprehensive search or security guarantee is made.


## Wikipedia knowledge search (M4.3b)

```powershell
python -m moxyshell web-search "Python programming language"
```

Uses the official English Wikipedia Action API at `en.wikipedia.org/w/api.php`
with project-identifying User-Agent and a single explicit search request;
no token or third-party search service is needed. Wikipedia is the default
when neither --provider nor --endpoint is supplied; legacy explicit provider
and endpoint options remain supported. The query is sent to
Wikimedia; do not submit sensitive data. Results are encyclopedia article
titles, source links and bounded extracted snippets. They are not independent
fact checks, live news coverage or global web search. Results are not
automatically opened or sent to AI; no automatic provider fallback.
Wikimedia usage and attribution terms apply to article content; see
[API documentation](https://www.mediawiki.org/wiki/API:Search) and
[API usage guidelines](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_API_Usage_Guidelines).

MOXYSHELL imposes no daily query count or mandatory API fee. Wikimedia and
SearXNG upstream engines can rate-limit or refuse requests; HTTP 429 and 503
are reported with retry-later guidance, not automatically retried or routed to
a different provider. Result and transfer budgets still apply. Search latency
is dependent on provider, network and local workload, not guaranteed.
