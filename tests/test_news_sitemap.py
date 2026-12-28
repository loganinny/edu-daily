import datetime as dt
import gzip
import unittest
from unittest.mock import patch

from scripts.edition import EASTERN
from scripts.fetch import collect
from scripts.news_sitemap import NEWS, SITE


class PublisherSitemapTests(unittest.TestCase):
    spec = ("美国", "The Boston Globe", "https://www.bostonglobe.com/arc/outboundfeeds/news-sitemap/?outputType=xml")
    now = dt.datetime(2026, 12, 27, 7, tzinfo=EASTERN)

    def test_publisher_dates_only_and_host_checked(self):
        def entry(host, stamp):
            return f"""<url><loc>https://{host}/local/article/</loc><lastmod>2026-12-26</lastmod>
                <news:news><news:title>University raises tuition</news:title>
                <news:publication_date>{stamp}</news:publication_date></news:news></url>"""
        feed = (f'<urlset xmlns="{SITE[1:-1]}" xmlns:news="{NEWS[1:-1]}">' +
                entry("www.bostonglobe.com","2026-12-27T04:59:59Z") +
                entry("www.bostonglobe.com","2026-12-27T05:00:00Z") +
                entry("www.bostonglobe.com","2026-12-25") +
                entry("www.bostonglobe.com","") +
                entry("notbostonglobe.com","2026-12-26") + "</urlset>")
        with patch("scripts.fetch.read_url", return_value=gzip.compress(feed.encode())):
            rows = collect(self.spec, None, self.now)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["date_evidence"], "publisher_sitemap")
        self.assertEqual(rows[0]["publication_date"], "2026-12-26")

    def test_no_fallback_to_modification_date(self):
        feed = f'<urlset xmlns="{SITE[1:-1]}"><url><loc>https://www.bostonglobe.com/local/article</loc><lastmod>2026-12-26</lastmod></url></urlset>'
        with patch("scripts.fetch.read_url", return_value=feed.encode()):
            with self.assertRaises(ValueError):
                collect(self.spec, None, self.now)
