import datetime as dt, unittest
from io import BytesIO
from unittest.mock import patch
from scripts.relevance import classify, school_match
from scripts.fetch import collect, tz
class QualityTests(unittest.TestCase):
    def test_no_spam(self):
        for title,source in [("Congratulations to FBI National Academy graduate elected class president","Facebook"),("JCJ names Wheeler president and Muscolino chief development officer","NEREJ"),("Rutgers Researcher Named President of National Gun Violence Prevention Research Society","Rutgers University"),("Summer Research Program Intern 2027","MIT")]:
            self.assertLess(classify(dict(title=title,source=source,region="美国"))[0],0,title)
        self.assertFalse(school_match("submit application"))
    def test_policy_and_science(self):
        for title,source,region,summary,url in [
        ("American Bar Association fights to retain law school accreditor role during appeal","Reuters","美国","The US Department of Education is considering the request.","https://reuters.com/article"),
        ("Even big-name colleges struggle financially as enrollment drops and costs rise","Washington Post","美国","","https://washingtonpost.com/article"),
        ("Breakthrough Simulation of High-Energy Particle Collisions on a Quantum Computer","California Institute of Technology","美国","","https://caltech.edu/news"),
        ("《科学》十大突破：AI变革数学居首 中国成果入选","新华社","中国","","https://news.cn/tech"),
        ("上海交大教授团队成果入选美国光学学会2026年全球光学进展","上海交通大学","中国","","https://sjtu.edu.cn/news"),
        ("Congress Opens Up GI Bill to Online, For-Profit Technical Programs","Inside Higher Ed","美国","","https://insidehighered.com/news"),
        ("Harvard University names new provost","Harvard University","美国","","https://harvard.edu/news")]:
            self.assertGreaterEqual(classify(dict(title=title,source=source,summary=summary,source_url=url,region=region))[0],80,title)
    def test_china_local_date(self):
        xml=b'<rss><channel><item><title>Research</title><pubDate>Fri, 18 Dec 2026 01:00:00 GMT</pubDate><link>https://example.edu.cn/1</link></item></channel></rss>'
        now=dt.datetime(2026,12,18,10,tzinfo=tz)
        with patch("scripts.fetch.urllib.request.urlopen",side_effect=lambda *a,**k:BytesIO(xml)):
            results=collect(("中国","Test","https://example.edu.cn/rss"),None,now)
            self.assertEqual(len(results),1)
            self.assertEqual(results[0]["edition_date"],"2026-12-18")
            self.assertEqual(results[0]["published"],"2026-12-17 20:00")
