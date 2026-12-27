import datetime as dt
import unittest
from io import BytesIO
from unittest.mock import patch

from collect import combine, cutoff_for, source_key, TZ
from scripts.campuses import SCHOOLS, IVY, campus_sources, campus_tags
from scripts.edition import target_day
from scripts.fetch import collect
from scripts.newsrooms import Page
from scripts.relevance import classify


class TestCollectionModes(unittest.TestCase):
    source = ("美国", "Test", "https://example.edu/rss")
    now = dt.datetime(2026, 12, 24, 12, tzinfo=TZ)

    def test_closed_day_includes_both_edges_even_after_incremental_checkpoint(self):
        times = ["Wed, 23 Dec 2026 04:59:59 GMT", "Wed, 23 Dec 2026 05:00:00 GMT",
                 "Thu, 24 Dec 2026 04:59:59 GMT", "Thu, 24 Dec 2026 05:00:00 GMT"]
        xml = '<rss><channel>'+''.join(f'<item><title>Study reveals finding {i}</title><pubDate>{t}</pubDate><link>https://example.edu/{i}</link></item>' for i,t in enumerate(times))+'</channel></rss>'
        since = self.now - dt.timedelta(minutes=10)
        with patch("scripts.fetch.urllib.request.urlopen",side_effect=lambda *a,**k:BytesIO(xml.encode())):
            for cp in (None, since):
                self.assertEqual([a['url'][-1] for a in collect(self.source,cp,self.now)],['1','2'])
        state={source_key(self.source):since.isoformat()}
        self.assertEqual(cutoff_for(state,self.source,"incremental",self.now.date()),since)
        self.assertIsNone(cutoff_for(state,self.source,"full",self.now.date()))
        self.assertIsNone(cutoff_for(state,self.source,"incremental",self.now.date()+dt.timedelta(days=1)))

    def test_new_york_dst_rollover(self):
        for instant, day in [('2026-03-09T03:30:00+00:00','2026-03-07'),
                             ('2026-11-02T04:30:00+00:00','2026-10-31')]:
            self.assertEqual(target_day(dt.datetime.fromisoformat(instant)).isoformat(),day)

    def test_atom_updated_and_renamed_edition_cannot_revive_old_reports(self):
        feed=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Study finds changes</title><updated>2026-12-23T15:00:00Z</updated><link href="https://example.edu/news"/></entry></feed>'
        with patch("scripts.fetch.urllib.request.urlopen",return_value=BytesIO(feed)):
            self.assertEqual(collect(self.source,None,self.now),[])
        target=target_day(self.now)
        n=dict(title="Yale appoints new provost",source="Yale University",url="https://yale.edu/a",
               published="2026-12-18",edition_date=str(target),region="美国",editor_verified=True,score=90)
        valid=dict(n,url="https://yale.edu/b",published="2026-12-23",edition_date="2026-12-24")
        rows,_=combine({"articles":[n,valid]},[],target)
        self.assertEqual([a['url'] for a in rows],[valid['url']])
        self.assertTrue(rows[0]['campuses'][0]['ivy'])

    def test_domain_scan_and_editorial_gate(self):
        self.assertEqual(len(list(campus_sources())),108)
        self.assertTrue(IVY.issubset(SCHOOLS))
        story=dict(region="美国",title="New study reveals why peer review misses fabricated citations",source="Haas News",url="https://newsroom.haas.berkeley.edu/study")
        self.assertGreaterEqual(classify(story)[0],75)
        self.assertEqual(campus_tags(story)[0]['label'],'加州大学伯克利分校')
        for title in ('Dissertation Proposal Announcement: Education Policy','CAPS/ISSS International Students Support Space'):
            self.assertLess(classify(dict(story,title=title))[0],0)

    def test_publisher_metadata(self):
        page=Page('<meta property="article:modified_time" content="2026-12-24"><script type="application/ld+json">{"@graph":[{"@type":"NewsArticle","datePublished":"2026-12-23","headline":"First title"}]}</script><h1>Original <i>title</i></h1>')
        self.assertEqual(page.article_fields()[:2],('Original title','2026-12-23'))
        self.assertFalse(Page('<meta property="article:modified_time" content="2026-12-23">').article_fields()[1])

    def test_search_index_date_is_not_publisher_evidence(self):
        from scripts.verify_publication import verify_index_rows
        target=target_day(self.now)
        article=dict(region="美国",title="University study reveals new findings",source="Penn Today",
                     source_url="https://upenn.edu",url="https://news.google.com/rss/articles/wrapped",
                     publication_date=str(target),published=str(target),score=80)
        self.assertEqual(combine({"articles":[article]},[article],target)[0],[])
        feed=b'<rss><channel><item><title>University study reveals new findings</title><link>https://www.bing.com/news/apiclick.aspx?url=https%3A%2F%2Fpenntoday.upenn.edu%2Fnews%2Fstudy</link></item></channel></rss>'
        for date, count in [('2026-12-23',1),('2025-12-23',0)]:
            doc=('<h1>University study reveals new findings</h1><meta property="article:published_time" content="'+date+'">').encode()
            with patch('scripts.verify_publication.read_url',side_effect=[feed,doc]):
                rows,skipped=verify_index_rows([article],target,[])
                self.assertEqual((len(rows),skipped),(count,1-count))
                if rows:self.assertEqual(rows[0]['url'],'https://penntoday.upenn.edu/news/study')

    def test_campus_oversight_from_media_is_not_a_routine_club_story(self):
        n = dict(region="美国", source="NYT Education",
                 source_url="https://rss.nytimes.com/services/xml/rss/nyt/Education.xml",
                 url="https://www.nytimes.com/2026/12/26/nyregion/cornell-jane-doe-chi-phi-adviser.html",
                 title="Chi Phi Fraternity Sued by Cornell’s Jane Doe Had an Adviser. Where Was He?")
        self.assertEqual(classify(n)[1], "教育要闻")
        self.assertEqual(campus_tags(n)[0]["name"], "Cornell University")
        self.assertGreaterEqual(classify(dict(n, title="Cornell settles financial aid lawsuit"))[0], 0)
        for title in ("Cornell fraternity welcomes new members", "Cornell fraternity hosts football game",
                      "Business sued by Cornell graduate", "What I Hate Most About A.I."):
            self.assertLess(classify(dict(n, title=title))[0], 0)
        self.assertLess(classify(dict(n, source="Anonymous", source_url="https://example.org"))[0], 0)

    def test_bu_index_excludes_navigation_and_old_stories(self):
        source = ("美国", "Boston University Today", "https://www.bu.edu/today/")
        index = b'<a href="/today/about">About</a><a href="/articles/2026/new-findings/">News</a>'
        for date, count in [("2026-12-23", 1), ("2026-12-22", 0)]:
            doc = ('<h1>New findings</h1><meta property="article:published_time" content="'+date+'">').encode()
            with patch("scripts.fetch.read_url", side_effect=[index, doc]) as read:
                self.assertEqual(len(collect(source, None, self.now)), count)
                self.assertEqual(read.call_args.args[0], "https://www.bu.edu/articles/2026/new-findings/")

    def test_dated_chinese_index_preserves_original_date(self):
        source = ("中国", "科学网", "https://news.sciencenet.cn/")
        index = b'<a href="/htmlnews/2026/12/123.shtm">item</a>'
        for stamp, count in [("2026/12/23", 1), ("2026/12/22", 0), ("", 0)]:
            doc = ('<meta charset="gbk"><title>大学科研团队取得重大突破—新闻—科学网</title>'
                   '<div>发布时间：' + stamp + '</div>').encode('gbk')
            with patch("scripts.fetch.read_url", side_effect=[index, doc]):
                rows = collect(source, None, self.now)
                self.assertEqual(len(rows), count)
                if count:
                    self.assertEqual(rows[0]["title"], "大学科研团队取得重大突破")
                    self.assertEqual(rows[0]["publication_date"], "2026-12-23")

    def test_counts_are_separate_for_each_region(self):
        from scripts.verify_publication import verify_index_rows
        stats = {region: {"confirmed_index_titles": 0, "unconfirmed_index_titles": 0}
                 for region in ("中国", "美国")}
        index = [dict(region=r, source_url="https://example.edu", url="https://news.google.com/a",
                      title=r+" university research", score=81) for r in stats]
        with patch("scripts.verify_publication.confirm", side_effect=lambda row, day:
                   dict(row, url="https://example.edu/a") if row["region"]=="美国" else None):
            verified, missed = verify_index_rows(index + index, target_day(self.now), [], stats)
        self.assertEqual((len(verified), missed), (1, 1))
        self.assertEqual(stats["中国"], {"confirmed_index_titles": 0, "unconfirmed_index_titles": 1})
        self.assertEqual(stats["美国"], {"confirmed_index_titles": 1, "unconfirmed_index_titles": 0})
