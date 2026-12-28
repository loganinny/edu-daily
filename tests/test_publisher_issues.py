import datetime as dt
import unittest
from unittest.mock import patch

from scripts.edition import EASTERN
from scripts.fetch import collect, dated_path_conflict
from scripts.periodicals import WIRE
from scripts.relevance import classify
from scripts.research import affiliations


class PublisherIssueTests(unittest.TestCase):
    now = dt.datetime(2026, 12, 28, 9, tzinfo=EASTERN)

    def test_newspaper_requires_actual_article_imprint(self):
        source = ("中国", "光明日报", "https://epaper.gmw.cn/gmrb/html/")
        label = "全国高校院所科技成果转化总合同金额突破新高"
        front = '<a href="node_02.html">第02版：要闻</a>'.encode()
        page = ('<a href="../../../content/202612/27/content_17.html"><i>全国高校院所</i>科技成果转化总合同金额突破新高</a>'
                '<a href="https://unrelated.example/content_12.html">大学</a>').encode()
        for stamp, valid in [('《光明日报》（2026年12月27日 02版）',True),
                             ('《光明日报》（2026年12月26日 02版）',False),
                             ('2026年12月27日',False)]:
            detail = f'<h1>{label}</h1><p>{stamp}</p>'.encode()
            with patch('scripts.fetch.read_url',side_effect=[front,page,detail]):
                if valid:
                    row, = collect(source,None,self.now)
                    self.assertEqual(row['publication_date'],'2026-12-27')
                    self.assertEqual(row['title'],label)
                    self.assertGreater(classify(row)[0],0)
                else:
                    with self.assertRaises(ValueError):
                        collect(source,None,self.now)

    def test_wire_page_and_headline_must_match_target_day(self):
        title = "海外大学中国留学生占比持续上升"
        listing = (f'<a href="/gj/2026/12-27/1200.shtml">{title}</a>'
                   f'<a href="//other.site/gj/2026/12-27/1200.shtml">{title}</a>').encode()
        old = f'<a href="/gj/2026/12-26/1.shtml">{title}</a>'.encode()
        for stamp, valid in [('2026-12-27',True), ('2026-12-26',False)]:
            page = f'<h1>{title}</h1>{stamp} 06:01:32 来源：中国新闻网'.encode()
            with patch('scripts.fetch.read_url',side_effect=[listing,old,page]):
                rows = collect(("中国","中国新闻网",WIRE),None,self.now)
                self.assertEqual(len(rows),int(valid))
                if rows:
                    self.assertGreater(classify(rows[0])[0],0)

    def test_do_not_refresh_old_url(self):
        for host in ('www.bostonglobe.com','www.nytimes.com'):
            self.assertTrue(dated_path_conflict(f'https://{host}/2026/12/05/old/', '2026-12-27'))
            self.assertFalse(dated_path_conflict(f'https://{host}/2026/12/27/new/', '2026-12-27'))

    def test_specific_programs_and_research_investment(self):
        for host,region,title in [
                ('news.nankai.edu.cn','中国','南开大学与中国农业银行签署国家卓越金融人才培养基地共建协议'),
                ('www.thepaper.cn','中国','清华大学和哥伦比亚大学AI金融硕士双学位合作发布'),
                ('www.inquirer.com','美国','How private donations helped fund new Philadelphia medical research centers in 2026')]:
            self.assertGreater(classify(dict(title=title,region=region,url='https://'+host+'/story'))[0],0)
        self.assertLess(classify(dict(title="大学双学位招生宣讲会",region="中国",url="https://news.nankai.edu.cn/"))[0],0)

    def test_unambiguous_research_names(self):
        names = affiliations("Researchers at UC Berkeley and the University of California, San Diego published their findings.")
        self.assertEqual(set(names),{"University of California Berkeley","University of California San Diego"})
        self.assertFalse(affiliations("The research team at Brown and Columbia published its findings."))
        self.assertFalse(affiliations("An MIT professor who was not involved in the study commented on its findings."))
