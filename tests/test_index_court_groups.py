import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
from scripts import indexing as i


class CourtIndexTests(unittest.TestCase):
    def make_snapshot(self, out):
        root = ET.Element("{%s}sitemapindex" % i.NS)
        shards = [i.SUPREME_SHARD] + [
            "/sitemap-courts-high-courts-%04d.xml.gz" % n for n in range(1, 314)]
        for path in shards:
            e = ET.SubElement(root, "{%s}sitemap" % i.NS)
            ET.SubElement(e, "{%s}loc" % i.NS).text = i.SITE+path
            (out/path[1:]).write_bytes(b"unchanged")
        i.save_xml(out/i.COURT_INDEX[1:], root)
        (out/"robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: "+i.SITE+i.COURT_INDEX+"\n")
        return shards

    def test_partition_preserves_originals_and_covers_all_shards(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            shards = self.make_snapshot(out)
            old = (out/i.COURT_INDEX[1:]).read_bytes()
            groups = i.publish_court_indexes(out)
            self.assertEqual([len(x) for x in groups.values()], [50]*6+[13])
            self.assertEqual([p for group in groups.values() for p in group], shards[1:])
            self.assertEqual((out/i.COURT_INDEX[1:]).read_bytes(), old)
            self.assertTrue(all((out/p[1:]).read_bytes() == b"unchanged" for p in shards))
            i.verify_court_indexes(lambda path: (out/path[1:]).read_text())
            robots = (out/"robots.txt").read_bytes()
            i.publish_court_indexes(out)
            self.assertEqual((out/"robots.txt").read_bytes(), robots)

    def test_missing_shard_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            self.make_snapshot(out)
            (out/"sitemap-courts-high-courts-0139.xml.gz").unlink()
            with self.assertRaises(ValueError):
                i.publish_court_indexes(out)

    def test_gap_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            self.make_snapshot(out)
            root = ET.parse(out/i.COURT_INDEX[1:]).getroot()
            root.remove(root[139])
            with self.assertRaises(ValueError):
                i.court_index_groups(root)
