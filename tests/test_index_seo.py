from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from unittest import TestCase
from unittest.mock import Mock
import json
import re
import subprocess
from scripts import seo, indexing, build

class SeoTests(TestCase):
    def test_bill_metadata_tracks_lifecycle(self):
        record={"title":"The Integrated Goods and Services Tax (Amendment) Bill, 2026"}
        desc=seo.bill_description(record,"Passed by both Houses","2026-12-28","Would amend the Integrated GST law.")
        self.assertIn("Integrated GST (IGST)",desc)
        self.assertIn("Passed by both Houses",desc)
        self.assertNotIn("assent",desc.lower())
        desc=seo.bill_description(record,"Withdrawn","2026-12-29","Archived bill.")
        self.assertIn("Withdrawn",desc)
        self.assertNotIn("Passed by both Houses",desc)

    def test_article_links_and_titles(self):
        p="/laws/constitution/art-182/"
        a="/laws/constitution/art-183/"
        bad="/laws/constitution/art-184/"
        pages={p:("key","Article 182","","","laws",True),a:("key","Article 183","","","laws",True),bad:("key","Article 184","","","laws",False)}
        self.assertIn("Chairman and Deputy Chairman",build.title("art-182.md"))
        links=seo.article_links(p,pages)
        self.assertIn(a,links)
        self.assertNotIn(bad,links)
        self.assertNotIn("art-168",links)
        self.assertEqual(seo.https_internal("http://openlawindia.org/a/?q=1#x"),"https://openlawindia.org/a/?q=1#x")
        self.assertEqual(seo.https_internal("http://example.org/a/"),"http://example.org/a/")
        self.assertIn('href="https://openlawindia.org/a/"',build.markdown("[local](http://openlawindia.org/a/)"))

    def test_bounded_links_no_personal_text(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"content/seo").mkdir(parents=True)
            ident="high-courts/bombay/appellate-side/2023/07/17/hcbm010146202018-1"
            (root/"content/seo/priority-orders.json").write_text(json.dumps([ident]))
            raw=lambda _: '---\ncase_no: "WP/1442/2018"\ncase_name: "PERSONAL NAME"\n---\nprivate body'
            result=seo.priority_court_links(root,raw)
            self.assertIn(ident,result)
            self.assertIn("WP/1442/2018",result)
            self.assertNotIn("PERSONAL NAME",result)
            self.assertNotIn("private body",result)
            self.assertEqual(seo.priority_court_links(root,lambda _: ""),"")

    def test_priority_metadata_hash(self):
        def page(path,title):
            return f'<head><title>{title}</title><link rel="canonical" href="{indexing.SITE+path}"></head><main><div id="app">same</div></main>'
        path="/laws/constitution/art-182/"
        self.assertNotEqual(indexing.digest(path,page(path,"before")),indexing.digest(path,page(path,"after")))
        path="/bills/example/"
        self.assertEqual(indexing.digest(path,page(path,"before")),indexing.digest(path,page(path,"after")))

    def test_https_redirect(self):
        opener=Mock()
        path="/laws/constitution/art-032/"
        opener.open.side_effect=HTTPError("http://openlawindia.org"+path,301,"redirect",{"Location":indexing.SITE+path},None)
        indexing.verify_https_redirect(path,opener)
        opener.open.side_effect=HTTPError("http://openlawindia.org"+path,302,"redirect",{"Location":indexing.SITE+path},None)
        with self.assertRaises(ValueError):indexing.verify_https_redirect(path,opener)

    def test_shared_court_metadata(self):
        source=(build.ROOT/"edge/worker.mjs").read_text()
        shared=source.split("// BEGIN SHARED COURT SEO",1)[1].split("// END SHARED COURT SEO",1)[0].split("\n",1)[1]
        code=shared+'''
const assert=require('node:assert/strict');
const id='high-courts/bombay/appellate-side/2023/07/17/hcbm010146202018-1';
const fields={case_no:'WP/1442/2018',cnr:'HCBM010146202018',court:'Bombay High Court',decided:'2023-07-17',case_name:'unknown'};
const seo=courtSeo(id,k=>fields[k]);
assert(seo.title.startsWith('WP/1442/2018 · Bombay High Court order'));
assert(seo.description.includes('2023-07-17'));
assert(!seo.title.includes('unknown'));
assert(seo.record==='HCBM010146202018');
const backup=courtSeo(id,()=> '');
assert(backup.title.includes('HCBM010146202018-1'));
assert(backup.title.includes('Bombay High Court'));
assert(courtSeo(id,k=>fields[k],'Verified topic','Verified summary').description.includes('Verified summary'));
'''
        subprocess.run(["node","-e",code],check=True)
