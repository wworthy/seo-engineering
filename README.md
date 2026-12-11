# SEO Engineering

A small, dependency-free toolkit that shows how technical SEO can be treated as engineering: deterministic audit checks over crawl exports, and typed JSON-LD builders for programmatic pages. Designed to run in CI or a scheduled batch so regressions are caught before they ship.

> **Sanitized reference examples.** The code and sample data were written for this repository. `example.com` and "Example Co" are placeholders; no client sites, data, or results are included.

## Architecture

```mermaid
flowchart LR
    Crawler[Site crawler export] --> Norm[Normalize URLs]
    Robots[robots.txt] --> Audit
    Sitemap[XML sitemap URLs] --> Audit
    Norm --> Audit[seo_audit checks]
    Audit --> Meta[Title / description / H1]
    Audit --> Canon[Canonical targets and chains]
    Audit --> Index[Indexability vs sitemap]
    Audit --> Dup[Duplicate titles / descriptions]
    Meta & Canon & Index & Dup --> Findings[(Findings JSON)]
    Findings --> CI{Any errors?}
    CI -->|yes| Fail[Exit 1: block release]
    CI -->|no| Pass[Exit 0]
    Data[(Structured business data)] --> Schema[schema_builder]
    Schema --> JSONLD[JSON-LD script tags in templates]
```

## Design principles

1. **Sitemaps list only indexable, self-canonical, 200 URLs.** Anything else is a contradiction search engines have to resolve for you.
2. **Canonicals point at final, indexable URLs.** No redirects, 404s, noindex targets, or chains.
3. **Findings, not opinions.** Each check emits `url`, `check`, `severity`, and `detail`, so results can be diffed run over run.
4. **Errors fail the build.** The CLI exits non-zero when any error-level finding exists.
5. **Structured data from data, not hand-written JSON.** Builders drop empty fields and escape `</` so generated markup is always valid.

## Walkthrough: auditing the sample crawl

`examples/sample-crawl.json` is a fictional eight-page site seeded with common problems. Running the audit surfaces, among others:

| URL (example.com) | Finding |
|---|---|
| `/services/roof-repair/` | Missing meta description, two H1s, title duplicated with `/services/` |
| `/blog/how-to-choose-a-contractor/` | Canonical points to a 301 redirect; title too long |
| `/old-page/` | 404 listed in sitemap |
| `/cart/` | Listed in sitemap but blocked by robots.txt |
| `/locations/springfield/` | In sitemap but never reached by the crawl |
| `/about/` | Indexable canonical page missing from sitemap |

The noindex `/thank-you/` page is correctly left out of the sitemap and produces no sitemap finding.

## Directory map

```
src/
  seo_audit.py       URL normalization, meta, canonical, indexability, sitemap, duplicate checks, CLI
  schema_builder.py  Organization, LocalBusiness, BreadcrumbList, FAQPage, Article, @graph, script tag
examples/
  sample-crawl.json  Fictional crawl export with robots.txt and sitemap list
tests/
  test_seo_audit.py  Unit tests for audit checks and schema builders
docs/
  architecture.md    Data model, check catalogue, trade-offs
```

## Quickstart

Requires Python 3.9+ and no third-party packages.

```bash
python3 -m unittest discover -s tests -t . -v
python3 -m src.seo_audit examples/sample-crawl.json   # exits 1 because the sample has errors
```

```python
from src import schema_builder as sb
print(sb.to_script_tag(sb.graph(
    sb.organization("Example Co", "https://www.example.com/"),
    sb.breadcrumb_list([("Home", "https://www.example.com/"), ("Services", "https://www.example.com/services/")]),
)))
```

## Related showcase repositories

| Repository | Focus |
|---|---|
| [engineering-portfolio](https://github.com/wworthy/engineering-portfolio) | Hub: systems architecture and technical leadership |
| [ai-agent-orchestration](https://github.com/wworthy/ai-agent-orchestration) | Multi-agent systems and MCP |
| [cloud-infrastructure-lab](https://github.com/wworthy/cloud-infrastructure-lab) | AWS, Linux, Nginx and DevOps |
| [seo-engineering](https://github.com/wworthy/seo-engineering) | Programmatic SEO and data analytics |
| [wordpress-framework-showcase](https://github.com/wworthy/wordpress-framework-showcase) | CMS architecture and automation |
| [saas-architecture-showcase](https://github.com/wworthy/saas-architecture-showcase) | Multi-tenant applications and API integrations |

## License

MIT. See [LICENSE](LICENSE).
