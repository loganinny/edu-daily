import unittest
from scripts.deduplicate import clean_title, canonical, merge
class TestDedup(unittest.TestCase):
    def test_suffix(self):
        self.assertEqual(clean_title("Research breakthrough | Newswise","Newswise"),"Research breakthrough")
    def test_url(self):
        self.assertEqual(canonical("https://example.org/a?utm_source=x"),"https://example.org/a")
    def test_primary(self):
        a=dict(title="Major research discovery at Rutgers University | Newswise",source="Newswise",url="https://example.org/a",score=90,published="2026-12-18 09:00")
        b=dict(a,title="Major research discovery at Rutgers University",source="Rutgers University",url="https://rutgers.edu/a")
        out=merge([a,b]); self.assertEqual(len(out),1); self.assertEqual(out[0]["url"],b["url"]); self.assertEqual(out[0]["related_sources"][0]["url"],a["url"])
        self.assertEqual(merge([b,a]),out)
