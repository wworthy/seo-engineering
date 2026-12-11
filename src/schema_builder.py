"""JSON-LD structured data builders (sanitized reference example).

Small, typed builders for common schema.org types used in programmatic SEO.
Builders drop empty values so pages never ship ``"telephone": ""`` style noise,
and ``to_script_tag`` escapes ``</`` so content cannot break out of the tag.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

CONTEXT = "https://schema.org"


def _clean(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned = {k: _clean(v) for k, v in value.items()}
        return {k: v for k, v in cleaned.items() if v not in (None, "", [], {})}
    if isinstance(value, list):
        return [v for v in (_clean(i) for i in value) if v not in (None, "", [], {})]
    return value


def organization(name: str, url: str, logo: Optional[str] = None,
                 same_as: Sequence[str] = ()) -> Dict[str, Any]:
    return _clean({"@context": CONTEXT, "@type": "Organization", "name": name, "url": url,
                   "logo": logo, "sameAs": list(same_as)})


def local_business(name: str, url: str, street: str, locality: str, region: str, postal_code: str,
                   country: str = "US", telephone: Optional[str] = None,
                   business_type: str = "LocalBusiness",
                   opening_hours: Sequence[str] = (), geo: Optional[Tuple[float, float]] = None) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "@context": CONTEXT, "@type": business_type, "name": name, "url": url, "telephone": telephone,
        "address": {"@type": "PostalAddress", "streetAddress": street, "addressLocality": locality,
                    "addressRegion": region, "postalCode": postal_code, "addressCountry": country},
        "openingHours": list(opening_hours),
    }
    if geo:
        data["geo"] = {"@type": "GeoCoordinates", "latitude": geo[0], "longitude": geo[1]}
    return _clean(data)


def breadcrumb_list(crumbs: Iterable[Tuple[str, str]]) -> Dict[str, Any]:
    items = [{"@type": "ListItem", "position": i, "name": name, "item": url}
             for i, (name, url) in enumerate(crumbs, start=1)]
    if not items:
        raise ValueError("breadcrumb list needs at least one item")
    return {"@context": CONTEXT, "@type": "BreadcrumbList", "itemListElement": items}


def faq_page(pairs: Iterable[Tuple[str, str]]) -> Dict[str, Any]:
    entities: List[Dict[str, Any]] = []
    for question, answer in pairs:
        if not question.strip() or not answer.strip():
            raise ValueError("FAQ questions and answers must be non-empty")
        entities.append({"@type": "Question", "name": question.strip(),
                         "acceptedAnswer": {"@type": "Answer", "text": answer.strip()}})
    return {"@context": CONTEXT, "@type": "FAQPage", "mainEntity": entities}


def article(headline: str, url: str, author: str, date_published: str,
            date_modified: Optional[str] = None, image: Optional[str] = None) -> Dict[str, Any]:
    if len(headline) > 110:
        raise ValueError("headline should be 110 characters or fewer")
    return _clean({"@context": CONTEXT, "@type": "Article", "headline": headline, "mainEntityOfPage": url,
                   "author": {"@type": "Person", "name": author}, "datePublished": date_published,
                   "dateModified": date_modified or date_published, "image": image})


def graph(*nodes: Dict[str, Any]) -> Dict[str, Any]:
    """Combine several nodes into one @graph document."""
    return {"@context": CONTEXT, "@graph": [{k: v for k, v in n.items() if k != "@context"} for n in nodes]}


def to_script_tag(data: Dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/ld+json">{payload}</script>'
