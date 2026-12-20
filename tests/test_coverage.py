import unittest
from collect import coverage_for, supplement_regions
from scripts.relevance import classify
from scripts.deduplicate import same_story

class CoverageTests(unittest.TestCase):
    rules={"minimum_total":15,"regional_target":6}
    def rows(self,cn,us):
        return [{"region":"中国"}]*cn+[{"region":"美国"}]*us
    def test_shortfall(self):
        self.assertEqual(coverage_for(self.rows(8,6),self.rules)["shortfall"],1)
        self.assertEqual(supplement_regions(self.rows(8,6),self.rules),["中国","美国"])
    def test_balanced(self):
        self.assertTrue(coverage_for(self.rows(8,7),self.rules)["met"])
        self.assertEqual(supplement_regions(self.rows(8,7),self.rules),[])
    def test_imbalance(self):
        self.assertFalse(coverage_for(self.rows(13,2),self.rules)["met"])
        self.assertEqual(supplement_regions(self.rows(13,2),self.rules),["美国"])
        self.assertEqual(supplement_regions(self.rows(13,2),self.rules,"中国"),[])
    def test_region_only(self):
        self.assertEqual(supplement_regions(self.rows(4,4),self.rules,"美国"),["美国"])
    def test_iu_alias(self):
        self.assertEqual(classify({"region":"美国","title":"Abra Bush named interim chancellor of IU Bloomington; David Reingold to return to faculty","source":"IU Today","source_url":"https://today.iu.edu"})[1],"人事变动")
    def test_iu_duplicate(self):
        self.assertTrue(same_story({"title":"Abra Bush named interim chancellor of IU Bloomington"},{"title":"Reingold steps down as IU Chancellor, Bush to serve as interim","summary":"David Reingold"}))
