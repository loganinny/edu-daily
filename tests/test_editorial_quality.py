import unittest
from scripts.deduplicate import same_story
from scripts.relevance import classify
from scripts.summarize import extract
from collect import edition_eligible
from xml.etree import ElementTree as ET
from datetime import date
class EditorialQuality(unittest.TestCase):
    def test_iu_variant(self):
        self.assertTrue(same_story({"title":"Abra Bush named interim chancellor of IU Bloomington; David Reingold to return to faculty"},{"title":"IU Bloomington Chancellor Reingold steps down, Jacobs dean appointed as interim"}))
    def test_court(self):
        self.assertEqual(classify({"region":"美国","title":"Court deals Trump setback in effort to ban foreign students at Harvard","source":"Reuters","source_url":"https://www.reuters.com"})[1],"教育政策")
    def test_harvard_variant(self):
        self.assertTrue(same_story({"title":"Court deals Trump setback in effort to ban foreign students at Harvard"},{"title":"Harvard’s International Students Case Against Trump Is Dismissed"}))
    def test_percentile_award(self):
        self.assertEqual(classify({"region":"中国","title":"喜报|周惠新教授入选2026全国高被引学者TOP5%","source":"大学"})[0],-1)
    def test_false_rss_summary(self):
        item=ET.fromstring('<item><description>&lt;ol&gt;&lt;li&gt;Article title&lt;/li&gt;&lt;/ol&gt;</description></item>')
        self.assertEqual(extract(item,"Article title","Reuters"),"")
    def test_real_cn_summary(self):
        item=ET.fromstring('<item><description>团队首次在原子尺度直接观测分子筛吸附结构演变，为工业分离领域高效材料设计提供新依据。相关成果发表在科学杂志。</description></item>')
        self.assertTrue(extract(item,"分子筛研究","中国科学院"))
    def test_old_report(self):
        self.assertFalse(edition_eligible({"edition_date":"2026-12-18","title":"一天2篇Nature!吉林大学科研团队超导研究取得重大突破!"},date(2026,12,18)))
