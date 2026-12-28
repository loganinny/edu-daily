import datetime as dt
import unittest
from unittest.mock import patch

from scripts.edition import EASTERN
from scripts.fetch import collect, date_fields
from scripts.newsrooms import Page
from scripts.relevance import classify


class PublisherCoverage(unittest.TestCase):
    def test_false_negatives(self):
        for title, url, summary, region in [
            ("探索评价激励有效举措 支撑中国特色高质量教材体系构建", "https://news.nankai.edu.cn/",
             "中国原创性教材建设评价激励机制改革试点工作总结会在南开大学召开", "中国"),
            ("高校、科研院所、领军企业齐发力，“学位+专项”如何协同育人？","https://www.thepaper.cn/", "", "中国"),
            ("周宏灏，捐4469万","https://m.bjnews.com.cn/", "中南大学教授周宏灏向中南大学教育基金会捐赠4469万元。","中国"),
            ("仰海峰教授获评“全国杰出专业技术人才”","https://news.pku.edu.cn/", "", "中国"),
            ("Surfacing the hidden architecture of synapses","https://news.mit.edu/",
             "MIT neuroscientists shed new light on the features and function of the brain’s signaling stations.", "美国"),
            ("Tuition at public colleges may double","https://www.highereddive.com/",
             "State lawmakers have proposed cuts to state university funding.", "美国")
        ]:
            self.assertGreater(classify(dict(region=region,url=url,title=title,summary=summary))[0], 0, title)

    def test_avoid_padding(self):
        for title, region, url in [
            ("高校迎新晚会在体育馆举行", "中国", "https://news.nankai.edu.cn/"),
            ("小学教材征订通知", "中国", "https://news.nankai.edu.cn/"),
            ("企业向社区捐赠1000万元助学基金", "中国", "https://www.bjnews.com.cn/"),
            ("Meet the students helping launch an admissions workshop", "美国", "https://news.mit.edu/"),
            ("A day at the campus bookstore", "美国", "https://news.mit.edu/")]:
            self.assertLess(classify(dict(region=region, url=url, title=title))[0], 0, title)

    def test_publication_label_split_across_html(self):
        page = Page('<title>新闻标题-南开要闻-南开大学</title><span>发稿时间：</span>2026年12月26日')
        self.assertEqual(page.article_fields()[:2], ("新闻标题", "2026-12-26"))
        self.assertFalse(Page('<p>更新时间：2026年12月26日</p>').article_fields()[1])
        self.assertEqual(date_fields("2026/12/26 14:39", "中国")["publication_date"], "2026-12-26")

    def test_index_link_does_not_set_publication_date(self):
        source = ("中国", "南开大学", "https://news.nankai.edu.cn/ywsd/index.shtml")
        doc = b'<a href="/ywsd/system/2026/12/26/030076081.shtml">story</a>'
        now = dt.datetime(2026,12,27,8,tzinfo=EASTERN)
        for stamp, expected in [("2026-12-26",1), ("2026-12-25",0), ("",0)]:
            story = f'<h1>报道</h1><div>发稿时间：{stamp}</div>'.encode()
            with patch("scripts.fetch.read_url", side_effect=[doc, story]):
                self.assertEqual(len(collect(source, None, now)), expected)
