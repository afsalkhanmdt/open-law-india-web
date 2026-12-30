import datetime as dt
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from scripts import indexing as ix

class IndexTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.d = dt.date(2026, 12, 28)
        self.paths = ["/recent/", "/bills/example/"]
        (self.out/"sitemap.xml").write_text("<sitemapindex><sitemap><loc>"+ix.SITE+"/sitemap-pages.xml</loc></sitemap></sitemapindex>")

    def build(self, prev=None, days=0, content="unchanged"):
        entries = ""
        for url in self.paths:
            entries += "<url><loc>"+ix.SITE+url+"</loc></url>"
            folder = self.out/url.strip("/")
            folder.mkdir(parents=True, exist_ok=True)
            (folder/"index.html").write_text('<head><link rel="canonical" href="'+ix.SITE+url+'"></head><main><div id="app">'+(content if url=="/bills/example/" else "content")+'</div></main>')
        (self.out/"sitemap-pages.xml").write_text("<urlset>"+entries+"</urlset>")
        return ix.publish(self.out, prev, self.d+dt.timedelta(days=days), "123")

    def test_history_and_expiry(self):
        base = self.build()
        self.assertIsNone(base["pages"]["/bills/example/"]["first"])
        self.assertNotIn("lastmod", (self.out/"sitemap-recent.xml").read_text())
        self.paths.append("/bills/new/")
        added = self.build(base, 1)
        self.assertEqual(added["check"], ["/bills/new/"])
        new = self.build(added, 2, "changed")
        self.assertEqual(new["check"], ["/bills/example/"])
        self.assertEqual(new["pages"]["/bills/new/"]["modified"], "2026-12-29")
        self.assertEqual(new["pages"]["/bills/example/"]["modified"], "2026-12-30")
        self.assertEqual(len(ET.parse(self.out/"sitemap-recent.xml").findall(".//{*}lastmod")),2)
        stable = self.build(new, 31, "changed")
        self.assertNotIn("/bills/new/", stable["recent"])
        self.assertIn("/bills/example/", stable["recent"])
        self.assertFalse(stable["check"])
        self.paths.remove("/bills/example/")
        self.assertNotIn("/bills/example/",self.build(stable, 32)["pages"])

    def test_checks(self):
        self.build()
        def request(path):
            file=self.out/path.strip("/")
            return (file/"index.html" if file.is_dir() else file).read_text()
        with patch.object(ix, "read_live", request), patch.object(ix, "verify_court_indexes") as court_check:
            ix.verify("123")
            court_check.assert_called_once_with(request)
        for invalid in ('<head></head>', '<head><link rel="canonical" href="'+ix.SITE+'/"><meta name="robots" content="noindex"></head><div id="app">'):
            with self.assertRaises(ValueError):
                ix.verify_page("/", invalid)
        with self.assertRaises(ValueError):
            ix.locations(ET.fromstring('<urlset><url><loc>https://other.org/</loc></url></urlset>'))
