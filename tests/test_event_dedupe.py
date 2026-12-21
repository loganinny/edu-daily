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

class GenericObituaryDedupe(unittest.TestCase):
    def rows(self,titles):
        return [{"title":t,"source":f"Source{i}","url":f"https://example.org/{i}","region":"中国","score":94,"published":"2026-12-21 08:00"} for i,t in enumerate(titles)]
    def test_actual_li_headlines(self):
        rows=self.rows(["痛别!李圭白院士逝世","市政工程与水处理技术专家李圭白院士逝世","中国工程院院士李圭白逝世,享年95岁"])
        items=merge(rows)
        self.assertEqual(len(items),1)
        self.assertEqual(len(items[0]["related_sources"]),2)
    def test_other_people_generalize(self):
        self.assertEqual(len(merge(self.rows(["某大学教授王小明逝世","痛别！王小明教授病逝","讣告：王小明去世"]))),1)
    def test_distinct_people_not_merged(self):
        self.assertEqual(len(merge(self.rows(["中国科学院院士王小明逝世，享年八十岁","中国科学院院士王小军逝世，享年八十岁"]))),2)
    def test_memorial_not_obituary(self):
        from scripts.deduplicate import obituary_person
        self.assertEqual(obituary_person({"title":"纪念王小明院士逝世一周年"}),"")
