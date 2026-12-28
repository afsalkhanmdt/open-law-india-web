import datetime as dt
import unittest
from scripts import index_watch as w

class WatchTests(unittest.TestCase):
    def setUp(self):
        self.day = dt.date(2026, 12, 28)
        self.rows = {"/bills/test/": (str(self.day),)*3, "/old/": (None,None,str(self.day))}
        self.unknown = {"verdict":"NEUTRAL", "coverageState":"URL is unknown to Google"}
        self.indexed = {"verdict":"PASS", "coverageState":"Indexed"}
        self.ledger = {}

    def run_day(self, age, results):
        return w.record(self.ledger, self.rows, results, self.day+dt.timedelta(days=age))

    def test_inspection_window(self):
        self.assertEqual(w.plan(self.rows,{},self.day),["/old/"])
        self.run_day(1,{p:self.unknown for p in self.rows})
        self.assertFalse(w.plan(self.rows,self.ledger["urls"],self.day+dt.timedelta(days=2)))
        check = self.run_day(3,{p:self.unknown for p in self.rows})
        self.assertEqual(len(check["alerts"]),2)
        self.assertEqual(self.run_day(3,{p:self.unknown for p in self.rows})["alerts"],[])
        self.assertIsNone(self.run_day(7,{"/old/":self.indexed})["stats"]["day7_percent"])
        stats=self.run_day(7,{"/bills/test/":self.indexed})["stats"]
        self.assertEqual(stats["day7_percent"],100)
        self.assertEqual(stats["mean_days_until_first_seen_indexed"],7)
        self.assertEqual(stats["day7_eligible"],1)
        self.assertEqual(w.plan(self.rows,self.ledger["urls"],self.day+dt.timedelta(days=14)),[])

    def test_failed_and_unindexed(self):
        self.assertEqual(self.run_day(3,{"/old/":{}})["errors"],["/old/"])
        self.assertTrue(self.run_day(7,{"/bills/test/":self.unknown})["stats"]["below_target"])
        self.assertEqual(self.run_day(14,{"/bills/test/":self.unknown})["alerts"][0][0],"14+ days")
        self.assertEqual(w.classify("/old/",dict(self.unknown,pageFetchState="NOT_FOUND")),"blocked")
        self.assertEqual(w.classify("/old/",dict(self.indexed,googleCanonical="https://openlawindia.org/")),"alternate")
        self.assertEqual(w.classify("/old/",dict(self.unknown,coverageState="Discovered - currently not indexed")),"discovered")

    def test_reject_partial(self):
        with self.assertRaises(ValueError):
            w.read_batch("INDEX_COUNT 2\nINDEX_BATCH []\nINDEX_END 1")
