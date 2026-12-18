import unittest
from scripts.relevance import classify, scholars
class TestScholarWatch(unittest.TestCase):
    def test_watchlist(self):
        self.assertGreaterEqual(len(scholars),100)
        for row in scholars:
            self.assertFalse(set(row)&{'email','phone','address','birthMonth'})
            self.assertTrue(all('待核' not in h['label'] for h in row['honors']))
    def test_named_academician(self):
        self.assertGreaterEqual(classify(dict(title="Kai Li receives major research award",source="Princeton University",source_url="https://princeton.edu",region="美国"))[0],90)
