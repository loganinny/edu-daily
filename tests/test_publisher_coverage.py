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


class OriginalSourceChecks(unittest.TestCase):
    def test_outdated_bjnews_report_cannot_return_as_new(self):
        from scripts.verify_publication import confirm
        title = "北京科技大学雄安校区在建体量最大组团主体结构全面封顶"
        row = dict(title=title, region="中国", source="新京报", source_url="https://www.bjnews.com.cn",
                   url="https://news.google.com/rss/articles/1", publication_date="2026-12-26")
        link = "https://www.bjnews.com.cn/detail/1787567010129718.html"
        feed = f"<rss><item><title>{title}</title><link>{link}</link></item></rss>".encode()
        doc = f'<h1>{title}</h1><meta property="article:published_time" content="2026-08-24">'.encode()
        with patch("scripts.verify_publication.read_url", side_effect=[feed,doc]):
            self.assertIsNone(confirm(row, dt.date(2026,12,26)))

    def test_search_fallback_requires_the_publisher_to_confirm(self):
        from scripts.verify_publication import confirm
        title = "华东师范大学获批留基委2027年创新型人才国际合作培养项目"
        row = dict(title=title, region="中国", source="华东师范大学", source_url="https://ecnu.edu.cn",
                   url="https://news.google.com/rss/articles/1")
        link = "https://sees.ecnu.edu.cn/test"
        feed = f"<rss><item><title>{title}</title><link>{link}</link></item></rss>".encode()
        doc = f'<h1>{title}</h1><div>发布时间：2026-12-26</div>'.encode()
        with patch("scripts.verify_publication.read_url", side_effect=[b"<rss/>",feed,doc]):
            verified = confirm(row, dt.date(2026,12,26))
        self.assertEqual(verified["url"],link)
        self.assertEqual(verified["publication_date"],"2026-12-26")
        self.assertGreater(verified["score"],0)

    def test_publisher_byline_cannot_use_a_date_from_other_stories(self):
        for url, text in [("https://news.mit.edu/x","December 26, 2026 Press Inquiries"),
                          ("https://news.xjtu.edu.cn/x", "日期：2026-12-26 12:31 浏览量："),
                          ("https://www.view.sdu.edu.cn/x", "2026年12月26日 点击数：")]:
            stamp = Page(text).article_fields(url)[1]
            self.assertEqual(date_fields(stamp,"美国")["publication_date"],"2026-12-26")
            self.assertFalse(Page(text).article_fields("https://unrelated.org")[1])
        self.assertFalse(Page("更新日期：2026-12-26 浏览量：").article_fields("https://news.xjtu.edu.cn/x")[1])
