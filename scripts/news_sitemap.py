"""Read original publication timestamps from publishers' dedicated news sitemaps.

A generic sitemap <lastmod> is *not* evidence of publication.
"""
import gzip
import io
import re
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

SITE = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
NEWS = "{http://www.google.com/schemas/sitemap-news/0.9}"
MAX_SIZE = 8_000_000
SITEMAPS = {
    "https://www.washingtonpost.com/sitemaps/news-sitemap.xml.gz",
    "https://www.bostonglobe.com/arc/outboundfeeds/news-sitemap/?outputType=xml",
    "https://apnews.com/news-sitemap-content.xml",
    "https://www.inquirer.com/sitemaps/48hour-news-sitemap-partner.xml",
    "https://www.timeshighereducation.com/googlenews.xml",
    "https://www.reuters.com/arc/outboundfeeds/news-sitemap-index/?outputType=xml",
    "https://www.theguardian.com/sitemaps/news.xml",
}


def same_publisher(url, root):
    p = urlsplit(url)
    return (p.scheme == "https" and p.netloc.removeprefix("www.") == urlsplit(root).netloc.removeprefix("www.")
            and len(p.path) > 1)


def read_xml(url, read):
    payload = read(url)
    if payload.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(payload)) as data:
            payload = data.read(MAX_SIZE + 1)
    if len(payload) > MAX_SIZE:
        raise ValueError("News sitemap too large")
    return ET.fromstring(payload)


def publisher_news(root, read):
    first = read_xml(root, read)
    docs = [first]
    if first.tag == SITE + "sitemapindex":
        links = [node.text for node in first.findall(SITE + "sitemap/" + SITE + "loc")
                 if node.text and same_publisher(node.text, root)]
        docs = [read_xml(url, read) for url in links[:3]]
    count = 0
    for doc in docs:
        if doc.tag != SITE + "urlset":
            raise ValueError("Not a news sitemap")
        for item in doc.findall(SITE + "url"):
            url = (item.findtext(SITE + "loc") or "").strip()
            news = item.find(NEWS + "news")
            if news is None or not same_publisher(url, root):
                continue
            title = (news.findtext(NEWS + "title") or "").strip()
            date = (news.findtext(NEWS + "publication_date") or "").strip()
            lang = news.findtext(NEWS + "publication/" + NEWS + "language") or "en"
            if not title or not date or not lang.lower().startswith("en"):
                continue
            count += 1
            if not re.search(r"\b(?:universit\w+|colleges?|campus|tuition|student[s]?|higher ed\w*|"
                             r"academic|admissions?|faculty|graduates?|academia|professors?|research\w*|"
                             r"Harvard|Yale|Cornell|Princeton|MIT|Dartmouth|Stanford|Pell grants?|"
                             r"education department|education secretary|accreditation|HBCUs?|NSF|NIH)\b", title, re.I):
                continue
            if urlsplit(root).hostname in ("www.theguardian.com", "www.timeshighereducation.com") and not re.search(
                    r"\b(?:US|USA|American|United States|Trump|Harvard|Yale|Cornell|Princeton|MIT|Stanford)\b|U\.S\.", title):
                continue
            yield date, title, url
    if not count:
        raise ValueError("No usable publication dates in news sitemap")
