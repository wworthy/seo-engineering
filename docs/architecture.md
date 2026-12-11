# Architecture notes

## Input contract

The audit consumes a JSON document with three parts, which most crawlers can export with light transformation:

| Key | Type | Notes |
|---|---|---|
| `pages[]` | objects | `url`, `status`, `title`, `meta_description`, `h1[]`, `canonical`, `noindex` |
| `sitemap[]` | strings | Every `<loc>` from the sitemap index and child sitemaps |
| `robots_txt` | string | Raw robots.txt body (optional) |

Keeping the auditor decoupled from the crawler means the same checks run against any crawl source, and tests can use small fixtures.

## Check catalogue

| Check | Severity | Rule |
|---|---|---|
| `title` | error / warning | Missing, or outside 15-60 characters |
| `meta_description` | warning / notice | Missing, or outside 70-160 characters |
| `h1` | warning | Not exactly one H1 |
| `canonical` | warning / error / notice | Missing; target non-200 or noindex; chain; cross-domain |
| `sitemap` | error / warning / notice | Non-indexable or robots-blocked URL in sitemap; non-self-canonical URL in sitemap; sitemap URL not crawled; indexable canonical URL missing from sitemap |
| `redirect` | error | Redirecting URL listed in sitemap |
| `duplicate_title`, `duplicate_meta_description` | warning | Same value across indexable 200 pages |

Length thresholds are heuristics for display truncation, not ranking rules, and are constants you can tune.

## URL normalization

Lowercase scheme and host, strip default ports and fragments, keep path case and query. Path case is preserved because many servers treat it as significant. Trailing-slash policy is intentionally not normalized: mismatches are real canonical issues and should surface.

## Programmatic pages

For template-driven pages (locations, services, categories):

* Generate JSON-LD from the same structured record that renders the page, so markup and visible content cannot drift.
* Use `@graph` to combine Organization, BreadcrumbList and page-specific nodes in one script tag.
* Gate publication: a page enters the sitemap only when it has unique title, description, H1, and enough unique body content to justify indexing.

## Trade-offs

* **Offline vs. live checks.** The auditor does not fetch URLs. That keeps it fast and deterministic; live status is the crawler's job.
* **stdlib robots parser.** `urllib.robotparser` covers standard allow/disallow rules but not every search-engine extension. Swap in a stricter parser if wildcard semantics matter.
* **Exit codes for CI.** Only `error` severity fails the build so teams can adopt the tool without blocking on notices.
