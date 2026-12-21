import datetime as dt, unittest
from collect import cutoff_for, combine, source_key, TZ
from scripts.fetch import collect
from unittest.mock import patch
from io import BytesIO

class TestCollectionModes(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,18,13,0,tzinfo=TZ)
        self.since=self.now-dt.timedelta(hours=1)
        self.source=("美国","Test","https://example.edu/rss")
    def test_checkpoint(self):
        state={source_key(self.source):self.since.isoformat()}
        self.assertEqual(cutoff_for(state,self.source,"incremental",self.now.date()),self.since-dt.timedelta(hours=6))
        self.assertIsNone(cutoff_for(state,self.source,"full",self.now.date()))
        self.assertIsNone(cutoff_for(state,self.source,"incremental",self.now.date()+dt.timedelta(days=1)))
    def test_full_and_incremental(self):
        rss=b'<rss><channel><item><title>Major research news</title><pubDate>Fri, 18 Dec 2026 16:00:00 GMT</pubDate><link>https://example.edu/1</link></item><item><title>Major award news</title><pubDate>Fri, 18 Dec 2026 17:30:00 GMT</pubDate><link>https://example.edu/2</link></item><item><title>Future news</title><pubDate>Fri, 18 Dec 2026 19:00:00 GMT</pubDate><link>https://example.edu/3</link></item></channel></rss>'
        with patch("scripts.fetch.urllib.request.urlopen",side_effect=lambda *a,**k:BytesIO(rss)):
            self.assertEqual(len(collect(self.source,None,self.now)),2)
            self.assertEqual(len(collect(self.source,self.since,self.now)),1)
    def test_preserve_and_dedupe(self):
        n=dict(title="Harvard University appoints new president",source="Harvard University",url="https://example.edu/1",published="2026-12-18 11:00",region="美国",score=5)
        cn=dict(n,title="重大教育政策",url="https://example.cn/2",region="中国")
        yesterday=dict(n,title="Yesterday",url="https://example.edu/old",published="2026-12-17 11:00")
        rows,added=combine({"articles":[n,yesterday]},[n.copy(),cn],self.now.date())
        self.assertEqual(len(rows),2)
        self.assertEqual(added,1)

    def test_previous_evening_and_china_next_local_day(self):
        now=dt.datetime(2026,12,21,8,0,tzinfo=TZ)
        rss=b'<rss><channel><item><title>Federal university grant</title><pubDate>Sun, 20 Dec 2026 22:00:00 GMT</pubDate><link>https://example.edu/previous</link></item><item><title>Earlier research report</title><pubDate>Fri, 18 Dec 2026 20:00:00 GMT</pubDate><link>https://example.edu/friday</link></item></channel></rss>'
        with patch("scripts.fetch.urllib.request.urlopen",side_effect=lambda *a,**k:BytesIO(rss)):
            self.assertEqual(len(collect(self.source,None,now)),1)
            self.assertEqual(len(collect(self.source,None,now,72)),2)
        now=dt.datetime(2026,12,21,19,0,tzinfo=TZ)
        rss=b'<rss><channel><item><title>University policy announcement</title><pubDate>Mon, 21 Dec 2026 22:00:00 GMT</pubDate><link>https://example.edu/china</link></item></channel></rss>'
        with patch("scripts.fetch.urllib.request.urlopen",side_effect=lambda *a,**k:BytesIO(rss)):
            self.assertEqual(collect(("中国","Test","https://example.edu/rss"),None,now)[0]["publication_date"],"2026-12-22")
