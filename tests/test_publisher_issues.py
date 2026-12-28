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

    def test_newer_campus_copy_cannot_republish_yesterdays_paper(self):
        from scripts.newsrooms import Page
        for markup in (
            '<div>来源： 光明日报客户端2026年12月26日发稿时间：2026-12-27</div>',
            '<div>发布时间: 2026-12-27</div><p>《中国教育报》2026年12月26日（记者 某）报道：</p>',
            '<meta name="datePublished" content="2026-12-27"><p>原载于2026年12月26日的报道</p>'
        ):
            self.assertFalse(Page(markup).article_fields("https://news.nankai.edu.cn/news")[1])
        for lead in ("2026年12月26日双方签署协议。","《中国教育报》2026年12月27日报道"):
            story=Page('<div>发布时间：2026-12-27</div><p>'+lead+'</p>')
            self.assertEqual(story.article_fields("https://news.buaa.edu.cn/news")[1], "2026-12-27")

    def test_date_in_university_path_may_be_creation_day(self):
        url="https://info.shmtu.edu.cn/xwfb/list.htm"
        doc='<a href="/2026/1225/c9561a335034/page.htm">科研</a>'.encode()
        detail='<h1>上海海事大学入选科技成果转化改革试点</h1>发布时间：2026-12-27浏览次数：10'.encode()
        with patch('scripts.fetch.read_url',side_effect=[doc,detail]):
            row,=collect(("中国","上海海事大学",url),None,self.now)
            self.assertEqual(row["publication_date"],'2026-12-27')

    def test_do_not_map_foreign_names_to_dc_campus_on_refresh(self):
        for name in ["Euro-American University Center in Brazil","American University of Beirut",
                     "American University in Cairo","Inter-American University"]:
            text=f'Researchers at {name} published a study.'
            self.assertEqual(affiliations(text),[])
            row=dict(title="New study published",url="https://www.psypost.org/article",region="美国",
                     date_evidence="publisher_page",research_institutions=["American University"],summary=text)
            self.assertLess(classify(row)[0],0)
        self.assertEqual(affiliations("Researchers at American University in Washington, DC published a study."),
                         ["American University"])

    def test_real_cn_wire_date_even_after_navigation(self):
        from scripts.newsrooms import Page
        page=Page('<b>菜单</b>'*270 + '<h1>中国留学生人数增长</h1><div>2026年12月27日 06:01 来 源：中国新闻网</div>')
        self.assertEqual(page.article_fields("https://www.chinanews.com.cn/gj/2026/12-27/1.shtml")[1],
                         "2026年12月27日")

    def test_one_headline_when_mobile_and_desktop_titles_repeat(self):
        from scripts.deduplicate import clean_title
        from collect import combine
        title = "哈萨克斯坦推进高等教育国际化 中国留学生占比持续上升"
        for separator in ("", " ", "\r\n                "):
            doubled=title+separator+title
            self.assertEqual(clean_title(doubled),title)
            row=dict(region="中国",source="中国新闻网",url="https://www.chinanews.com.cn/gj/2026/12-27/1.shtml",
                     published="2026-12-27",publication_date="2026-12-27",title=doubled)
            retained, added=combine({"articles":[row]},[],dt.date(2026,12,27))
            self.assertEqual([x["title"] for x in retained], [title])
            self.assertEqual(added,0)
        self.assertEqual(clean_title(title+" "+title+"的原因"),title+" "+title+"的原因")
