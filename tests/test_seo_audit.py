import json
import os
import unittest

from src import schema_builder as sb
from src.seo_audit import audit, normalize_url, summarize

HERE = os.path.dirname(__file__)
with open(os.path.join(HERE, "..", "examples", "sample-crawl.json"), encoding="utf-8") as fh:
    CRAWL = json.load(fh)


def find(findings, url_part, check):
    return [f for f in findings if url_part in f.url and f.check == check]


class NormalizeTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_url("HTTPS://WWW.Example.com:443/Path#frag"), "https://www.example.com/Path")
        self.assertEqual(normalize_url("http://example.com"), "http://example.com/")
        self.assertEqual(normalize_url("http://example.com:8080/a"), "http://example.com:8080/a")


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.findings = audit(CRAWL)

    def test_clean_page_has_no_findings(self):
        self.assertEqual([f for f in self.findings if f.url == "https://www.example.com/"], [])

    def test_meta_problems(self):
        self.assertTrue(find(self.findings, "roof-repair", "meta_description"))
        self.assertTrue(find(self.findings, "roof-repair", "h1"))
        self.assertTrue(find(self.findings, "choose-a-contractor", "title"))

    def test_duplicate_titles(self):
        dups = [f.url for f in self.findings if f.check == "duplicate_title"]
        self.assertIn("https://www.example.com/services/", dups)
        self.assertIn("https://www.example.com/services/roof-repair/", dups)

    def test_canonical_to_redirect(self):
        hits = find(self.findings, "how-to-choose", "canonical")
        self.assertTrue(any(f.severity == "error" and "301" in f.detail for f in hits))

    def test_sitemap_issues(self):
        self.assertTrue(any(f.severity == "error" for f in find(self.findings, "old-page", "sitemap")))
        self.assertTrue(any("robots" in f.detail for f in find(self.findings, "/cart/", "sitemap")))
        self.assertTrue(any("not found in crawl" in f.detail for f in find(self.findings, "springfield", "sitemap")))
        self.assertTrue(find(self.findings, "/about/", "sitemap"))
        self.assertFalse(find(self.findings, "thank-you", "sitemap"))

    def test_summary_shape(self):
        summary = summarize(self.findings)
        self.assertIn("sitemap", summary)
        self.assertTrue(all(isinstance(v, dict) for v in summary.values()))


class SchemaTests(unittest.TestCase):
    def test_local_business_drops_empty(self):
        data = sb.local_business("Example Co", "https://www.example.com/", "1 Main St", "Springfield",
                                 "IL", "00000", telephone="")
        self.assertNotIn("telephone", data)
        self.assertNotIn("openingHours", data)
        self.assertEqual(data["address"]["addressCountry"], "US")

    def test_breadcrumbs_and_faq(self):
        bc = sb.breadcrumb_list([("Home", "https://www.example.com/"), ("Services", "https://www.example.com/services/")])
        self.assertEqual(bc["itemListElement"][1]["position"], 2)
        with self.assertRaises(ValueError):
            sb.faq_page([("Q?", " ")])

    def test_graph_and_script_escape(self):
        doc = sb.graph(sb.organization("Example Co", "https://www.example.com/"),
                       sb.faq_page([("Is </script> safe?", "Yes.")]))
        self.assertEqual(len(doc["@graph"]), 2)
        tag = sb.to_script_tag(doc)
        self.assertEqual(tag.count("</script>"), 1)
        self.assertTrue(tag.endswith("</script>"))

    def test_article_headline_limit(self):
        with self.assertRaises(ValueError):
            sb.article("x" * 111, "https://www.example.com/a", "Author", "2026-01-01")


if __name__ == "__main__":
    unittest.main()
