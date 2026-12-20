import datetime as dt, hashlib
import unittest
from collect import combine, coverage_for, supplement_regions
from scripts.deduplicate import merge
from scripts.relevance import classify

class ReleaseQuality(unittest.TestCase):
    def test_balance_is_not_just_total(self):
        rules={"minimum_total":30,"regional_target":15}
        rows=[{"region":"美国"}]*29+[{"region":"中国"}]
        c=coverage_for(rows,rules)
        self.assertFalse(c["met"])
        self.assertEqual(c["regional_shortfall"],{"美国":0,"中国":14})
        self.assertEqual(supplement_regions(rows,rules),["中国"])
    def test_cap_reserves_region(self):
        rows=[]
        for region,count,score in [("美国",120,99),("中国",15,83)]:
            for i in range(count):
                rows.append(dict(title=hashlib.sha256(f"{region}-{i}".encode()).hexdigest(),source="Test",url=f"https://example.edu/{region}/{i}",region=region,published="2026-12-18 10:00",score=score,editor_verified=True))
        selected,_=combine({},rows,dt.date(2026,12,18))
        self.assertEqual(len(selected),100)
        self.assertEqual(sum(x["region"]=="中国" for x in selected),15)
    def test_distinct_cross_region_headline(self):
        a=dict(title="National university research funding announcement",region="美国",url="https://a.edu/a",source="A",score=90,published="2026-12-18")
        b=dict(a,region="中国",url="https://b.edu.cn/b",source="B")
        self.assertEqual(len(merge([a,b])),2)
    def test_major_reform_not_campus_fluff(self):
        a=dict(title="Harvard University announces major restructuring and faculty layoffs",source="Harvard University",source_url="https://harvard.edu",region="美国")
        self.assertGreaterEqual(classify(a)[0],80)
        self.assertLess(classify(dict(a,title="Harvard University student spotlight workshop"))[0],0)
