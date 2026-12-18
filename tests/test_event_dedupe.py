import unittest
from scripts.deduplicate import merge
class EventDedupe(unittest.TestCase):
    def test_multiple_headlines_one_event(self):
        rows=[]
        for t in ["中国工程院首批院士、光学泰斗金国藩逝世","我国光学仪器领域主要奠基人金国藩院士逝世","清华大学发布讣告：金国藩逝世"]:
            rows.append({"title":t,"source":"Test","url":"https://example.org/"+str(len(rows)),"score":94,"published":"2026-12-18","region":"中国"})
        self.assertEqual(len(merge(rows)),1)
    def test_separate_events(self):
        rows=[{"title":t,"source":"Test","url":"https://example.org/"+str(i),"score":90,"published":"2026-12-18","region":"中国"} for i,t in enumerate(["上海交大成果入选全球光学进展","《科学》十大突破：AI数学居首","胶球成果入选《科学》年度十大科学突破"])]
        self.assertEqual(len(merge(rows)),2)
