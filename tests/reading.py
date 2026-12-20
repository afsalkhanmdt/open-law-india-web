"""Offline build checks. Run python -m unittest discover -s tests -p reading.py."""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
from scripts import build as b


class Reading(TestCase):
    def test_site(self):
        def contents(path):
            if path=="central/acts":
                return [dict(type="dir", name="test", path=path+"/test")]
            if path=="constitution":
                return [dict(type="file", name=f, path=path+"/"+f) for f in ["art-021.md","art-021-a.md"]]
            return []

        drafts=[dict(state="open",number=i,title=t,path="draft",repo="x",sha="y",html_url="https://github.com/example")
                for i,t in enumerate(["Software Security and User Protection Bill","Independent draft","Public services"],1)]
        def fetch(tasks):
            return {t[0]:"# Example\\n\\nPrepared for public consultation: 20 December 2026" for t in tasks}

        with TemporaryDirectory() as tmp, patch.multiple(b, citizen_snapshots=lambda:[dict(id=8,body="Test idea",draft="Proof of concept",versions=[dict(id=15,body="Proposed change",created=100)])], OUT=Path(tmp), PAGES={}, EVENTS=[], ROUTES={}, contents=contents, snapshot=lambda k:[] if k=="bills" else drafts, fetch_many=fetch, bill_full_text=lambda pdf:""):
            b.build()
            self.assertIn('revision-15',(b.OUT/'proposals/community-8/index.html').read_text())
            self.assertNotIn('googletagmanager',(b.OUT/'track/index.html').read_text())
            self.assertIn('/issues/',(b.OUT/'index.html').read_text())
            for key,slug in b.SLUGS.items():
                old=(b.OUT/key/"index.html").read_text()
                new=(b.OUT/"proposals"/slug/"index.html").read_text()
                self.assertIn("/proposals/"+slug+"/",old)
                self.assertIn("location.hash",old)
                self.assertIn('data-topic="'+key+'"',new)
                self.assertLess(new.index("class='tldr'"),new.index("class='paper'"))
                self.assertLess(new.index("class='paper'"),new.index('id="discussion"'))
                self.assertIn(slug,(b.OUT/"sitemap-proposals.xml").read_text())
            archive=(b.OUT/"laws/constitution/index.html").read_text()
            self.assertIn("Article 21A", archive)
            self.assertIn("Article 21 — Protection", archive)
            self.assertNotIn("Article 021", archive)

    def test_markdown(self):
        output=b.markdown("""# Draft
## Sources
- [Policy](https://www.cert-in.org.in/RVDCP.jsp)
  - **bold** *italic* [law](/laws/) [^x]
- [bad](javascript:alert(1))
- [bad](//example.org)
<script>alert(1)</script>

| Text | New |
| --- | --- |
| A | B |
[^x]: Note""")
        for expected in ['href="https://www.cert-in.org.in/RVDCP.jsp"', 'href="/laws/"', '<strong>bold</strong>', '<em>italic</em>', '<table>', 'id="note-x"', 'href="#doc-sources"','<ul><li>']:
            self.assertIn(expected,output)
        for invalid in ['javascript:', 'href="//', '<script>']:
            self.assertNotIn(invalid,output)
