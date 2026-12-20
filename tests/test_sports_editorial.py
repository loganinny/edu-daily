import datetime as dt, unittest
from collect import combine, edition_eligible
from scripts.relevance import classify, hard_exclusion
from scripts.deduplicate import merge

class SportsEditorial(unittest.TestCase):
    def article(self,title,region="美国",source="Reuters",**kw):
        return dict(title=title,region=region,source=source,source_url="https://reuters.com",url="https://example.org/"+str(abs(hash(title))),published="2026-12-20",edition_date="2026-12-20",score=95,**kw)
    def test_real_false_positives(self):
        titles=["US Senate sends college sports overhaul to Trump",
                "Protect College Sports Act passes Senate in overnight flurry, sending bill to President Trump - The Athletic",
                "Congress approves sweeping overhaul of college sports, sending it to Trump",
                "Senate passes landmark college sports bill, sending it to Trump",
                "University names new athletics director","NCAA approves new eligibility regulations",
                "College playoff rankings released"]
        for title in titles:
            n=self.article(title)
            self.assertLess(classify(n)[0],0,title)
            self.assertFalse(edition_eligible(dict(n,editor_verified=True),dt.date(2026,12,20)))
        self.assertEqual(len(merge([self.article(t) for t in titles[:4]])),1)
    def test_retention_and_curated_gate(self):
        n=self.article("Senate passes landmark college sports bill",editor_verified=True)
        self.assertEqual(combine({"articles":[n]},[n],dt.date(2026,12,20))[0],[])
    def test_real_education_preserved(self):
        for t in ["Senate passes College Transparency Act","Harvard University names new provost","Court deals Trump setback in effort to ban foreign students at Harvard","Colleges face major budget deficits amid enrollment declines"]:
            self.assertGreaterEqual(classify(self.article(t))[0],80,t)
    def test_china_false_positives(self):
        for t in ["我校96名学者入选2026中国知网高被引学者名单","党委学生工作部专题传达学习习近平总书记对高校思想政治工作重要指示精神","国内首次实现在运线路不停电融冰作业","宁夏中部弧形山地首次发现岩画群"]:
            self.assertLess(classify(self.article(t,"中国","新华网",summary=""))[0],0,t)
