import datetime as dt
import unittest
from unittest.mock import patch
from scripts.campuses import campus_tags
from scripts.fetch import collect, tz
from scripts.relevance import classify


class ResearchTests(unittest.TestCase):
    def test_research_must_have_participating_university_and_date(self):
        title = "Scientists reveal a new finding"
        feed = (f"<rss><channel><item><pubDate>Sat, 26 Dec 2026 12:00:00 GMT</pubDate><title>{title}</title>"
                "<link>https://scitechdaily.com/study/</link></item></channel></rss>").encode()
        for date, school, accepted in [("2026-12-26","New York University",True),
                                        ("2026-12-26","New Jersey Institute of Technology",True),
                                        ("2026-12-26","Henan University",False),
                                        ("2026-12-26","New York",False),
                                        ("2026-12-25","New York University",False)]:
            story = (f'<meta name="datePublished" content="{date}"><h1>{title}</h1>'
                     f'<p>Researchers at {school} have discovered an effect in the new study.</p>'
                     '<aside>Other stories from Columbia University</aside>').encode()
            with patch("scripts.fetch.read_url",side_effect=[feed,story]):
                row, = collect(("美国","SciTechDaily","https://scitechdaily.com/feed/"), None,
                               dt.datetime(2026,12,27,8,tzinfo=tz))
            self.assertEqual(classify(row)[0]>=0, accepted)
            if accepted:
                self.assertEqual(campus_tags(row)[0]["name"],school)

    def test_unverified_index_does_not_prove_participation(self):
        row = dict(region="美国", title="Scientists reveal a new finding", source="SciTechDaily",
                   url="https://news.google.com/story", source_url="https://scitechdaily.com",
                   summary="Researchers at New York University said they found an effect.")
        self.assertLess(classify(row)[0],0)
