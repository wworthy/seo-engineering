"""Programmatic SEO audit checks (sanitized reference example).

Input is a crawl export (one record per URL) plus the site's robots.txt and
sitemap URL list. Output is a list of findings with a severity and a fix hint.
The checks are deterministic and offline so they can run in CI or a batch job.

Usage:
    python3 -m src.seo_audit examples/sample-crawl.json
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from typing import Dict, Iterable, List, Optional
from urllib.parse import urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

TITLE_MIN, TITLE_MAX = 15, 60
DESC_MIN, DESC_MAX = 70, 160


@dataclass(frozen=True)
class Finding:
    url: str
    check: str
    severity: str  # "error" | "warning" | "notice"
    detail: str


def normalize_url(url: str) -> str:
    """Lowercase scheme/host, drop fragments and default ports, keep path case."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    port = parts.port
    if port and not ((parts.scheme == "http" and port == 80) or (parts.scheme == "https" and port == 443)):
        host = f"{host}:{port}"
    path = parts.path or "/"
    return urlunsplit((parts.scheme.lower(), host, path, parts.query, ""))


def check_meta(page: Dict) -> List[Finding]:
    url = page["url"]
    out: List[Finding] = []
    title = (page.get("title") or "").strip()
    desc = (page.get("meta_description") or "").strip()
    h1s = page.get("h1") or []
    if not title:
        out.append(Finding(url, "title", "error", "missing <title>"))
    elif not TITLE_MIN <= len(title) <= TITLE_MAX:
        out.append(Finding(url, "title", "warning", f"title length {len(title)} outside {TITLE_MIN}-{TITLE_MAX}"))
    if not desc:
        out.append(Finding(url, "meta_description", "warning", "missing meta description"))
    elif not DESC_MIN <= len(desc) <= DESC_MAX:
        out.append(Finding(url, "meta_description", "notice",
                           f"description length {len(desc)} outside {DESC_MIN}-{DESC_MAX}"))
    if len(h1s) != 1:
        out.append(Finding(url, "h1", "warning", f"expected exactly one H1, found {len(h1s)}"))
    return out


def check_canonical(page: Dict, known_urls: Dict[str, Dict]) -> List[Finding]:
    url = page["url"]
    canonical = page.get("canonical")
    if page.get("status") != 200:
        return []
    if not canonical:
        return [Finding(url, "canonical", "warning", "missing rel=canonical")]
    target = normalize_url(canonical)
    out: List[Finding] = []
    if urlsplit(target).netloc != urlsplit(normalize_url(url)).netloc:
        out.append(Finding(url, "canonical", "notice", f"cross-domain canonical to {target}"))
    linked = known_urls.get(target)
    if linked is not None and target != normalize_url(url):
        if linked.get("status") != 200:
            out.append(Finding(url, "canonical", "error", f"canonical points to HTTP {linked.get('status')}"))
        elif linked.get("noindex"):
            out.append(Finding(url, "canonical", "error", "canonical points to a noindex page"))
        elif normalize_url(linked.get("canonical") or target) != target:
            out.append(Finding(url, "canonical", "warning", "canonical chain (target canonicalizes elsewhere)"))
    return out


def check_indexability(page: Dict, robots: Optional[RobotFileParser], in_sitemap: bool) -> List[Finding]:
    url = page["url"]
    out: List[Finding] = []
    blocked = robots is not None and not robots.can_fetch("*", url)
    indexable = page.get("status") == 200 and not page.get("noindex") and not blocked
    canonical_self = normalize_url(page.get("canonical") or url) == normalize_url(url)
    if in_sitemap and not indexable:
        reason = "blocked by robots.txt" if blocked else ("noindex" if page.get("noindex") else f"HTTP {page.get('status')}")
        out.append(Finding(url, "sitemap", "error", f"listed in sitemap but not indexable ({reason})"))
    if in_sitemap and indexable and not canonical_self:
        out.append(Finding(url, "sitemap", "warning", "listed in sitemap but canonicalizes to another URL"))
    if indexable and canonical_self and not in_sitemap:
        out.append(Finding(url, "sitemap", "notice", "indexable canonical URL missing from sitemap"))
    if page.get("status") in (301, 302, 307, 308) and in_sitemap:
        out.append(Finding(url, "redirect", "error", "redirecting URL listed in sitemap"))
    return out


def check_duplicates(pages: Iterable[Dict]) -> List[Finding]:
    out: List[Finding] = []
    for field_name in ("title", "meta_description"):
        groups: Dict[str, List[str]] = defaultdict(list)
        for p in pages:
            value = (p.get(field_name) or "").strip().lower()
            if value and p.get("status") == 200 and not p.get("noindex"):
                groups[value].append(p["url"])
        for urls in groups.values():
            if len(urls) > 1:
                for u in urls:
                    out.append(Finding(u, f"duplicate_{field_name}", "warning",
                                       f"shared with {len(urls) - 1} other page(s)"))
    return out


def audit(crawl: Dict) -> List[Finding]:
    pages = crawl["pages"]
    known = {normalize_url(p["url"]): p for p in pages}
    sitemap = {normalize_url(u) for u in crawl.get("sitemap", [])}
    robots: Optional[RobotFileParser] = None
    if crawl.get("robots_txt") is not None:
        robots = RobotFileParser()
        robots.parse(crawl["robots_txt"].splitlines())
    findings: List[Finding] = []
    for page in pages:
        if page.get("status") == 200:
            findings.extend(check_meta(page))
        findings.extend(check_canonical(page, known))
        findings.extend(check_indexability(page, robots, normalize_url(page["url"]) in sitemap))
    for missing in sorted(sitemap - set(known)):
        if robots is not None and not robots.can_fetch("*", missing):
            findings.append(Finding(missing, "sitemap", "error", "listed in sitemap but blocked by robots.txt"))
        else:
            findings.append(Finding(missing, "sitemap", "warning", "sitemap URL was not found in crawl"))
    findings.extend(check_duplicates(pages))
    return findings


def summarize(findings: List[Finding]) -> Dict[str, Dict[str, int]]:
    by_check: Dict[str, Counter] = defaultdict(Counter)
    for f in findings:
        by_check[f.check][f.severity] += 1
    return {k: dict(v) for k, v in sorted(by_check.items())}


def main(argv: List[str]) -> int:
    if len(argv) != 2:
        print("usage: python3 -m src.seo_audit <crawl.json>", file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as fh:
        crawl = json.load(fh)
    findings = audit(crawl)
    print(json.dumps({"summary": summarize(findings), "findings": [asdict(f) for f in findings]}, indent=2))
    return 1 if any(f.severity == "error" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
