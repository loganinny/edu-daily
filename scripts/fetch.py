import datetime as dt
import random
import re
import time
import threading
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import format_datetime, parsedate_to_datetime

from scripts.deduplicate import clean_title
from scripts.edition import EASTERN as tz, region_zone, target_day
from scripts.newsrooms import INDEXES, articles, publisher_page
from scripts.periodicals import PAPERS, WIRE, stories
from scripts.news_sitemap import SITEMAPS, publisher_news
from scripts.relevance import hard_exclusion
from scripts.summarize import extract
from scripts.research import SCIENCE_HOSTS, check_research, domain

ATOM = "{http://www.w3.org/2005/Atom}"
RDF = "{http://purl.org/rss/1.0/}"
DC = "{http://purl.org/dc/elements/1.1/}"


# Leave publisher reads independent of the much larger batch of search requests.
_SEARCH_SLOTS = threading.BoundedSemaphore(3)


def read_url(url, since=None):
    if urllib.parse.urlsplit(url).hostname == "news.google.com":
        with _SEARCH_SLOTS:
            return _request(url, since)
    return _request(url, since)


def _request(url, since=None):
    headers = {"User-Agent": "EduDaily/1.0 (+https://loganinny.github.io/edu-daily/)"}
    if since:
        headers["If-Modified-Since"] = format_datetime(since.astimezone(dt.timezone.utc), usegmt=True)
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=7) as response:
                return response.read(3_000_000)
        except (urllib.error.URLError, TimeoutError) as error:
            code = getattr(error, "code", None)
            if code == 304:
                return b""
            if code == 429 and not attempt:
                delay = (getattr(error, "headers", None) or {}).get("Retry-After", "")
                if delay and (not delay.isdecimal() or int(delay) > 10):
                    raise
                time.sleep(max(2, int(delay or "0")) + random.random())
                continue
            if attempt or code not in (500, 502, 503, 504):
                raise
            time.sleep(1 + random.random())


def date_fields(raw, region):
    if not raw:
        return {}
    if not isinstance(raw, str):
        return {}
    raw = raw.strip()
    localized = re.fullmatch(r"(\d{4})[年./-](\d{1,2})[月./-](\d{1,2})日?(?:\s+\d\d?:\d\d(?::\d\d)?)?", raw)
    if localized:
        raw = f"{localized[1]}-{localized[2].zfill(2)}-{localized[3].zfill(2)}"
    if re.fullmatch(r"\d{4}[-/]\d{2}[-/]\d{2}", raw):
        try:
            day = dt.date.fromisoformat(raw.replace("/", "-")).isoformat()
        except ValueError:
            return {}
        return {"publication_date": day, "published": day}
    try:
        try:
            stamp = parsedate_to_datetime(raw)
        except (TypeError, ValueError, OverflowError):
            stamp = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            return date_fields(stamp.date().isoformat(), region)
        eastern = stamp.astimezone(tz)
        return {"publication_date": stamp.astimezone(region_zone(region)).date().isoformat(),
                "published": eastern.strftime("%Y-%m-%d %H:%M"), "published_at": eastern.isoformat()}
    except (TypeError, ValueError, OverflowError):
        return {}


def dated_path_conflict(link, day):
    if domain(link) not in {"nytimes.com", "bostonglobe.com", "washingtonpost.com", "inquirer.com"}:
        return False
    stamp = re.match(r"^/(20\d\d)/(\d\d)/(\d\d)/", urllib.parse.urlsplit(link).path)
    return bool(stamp and "-".join(stamp.groups()) != day)


def collect(source_spec, since=None, until=None):
    target = target_day(until or dt.datetime.now(tz))
    day = target.isoformat()
    region, source, query = source_spec
    direct = query.startswith("https://")
    out = []

    def record(raw_date, title, url, publisher, source_url, summary="", doi=""):
        dates = date_fields(raw_date, region)
        if dates.get("publication_date") != day or not url.startswith(("https://", "http://")):
            return
        title = clean_title(title, publisher)
        row = dict(title=title, source=publisher, source_url=source_url, url=url, region=region,
                   edition_date=day, summary=summary, summary_kind="source_excerpt" if summary else "unavailable", **dates)
        if doi:
            row["research_doi"] = doi.lower()
        if title and publisher and not hard_exclusion(row):
            if direct:
                row["date_evidence"] = ("publisher_sitemap" if query in SITEMAPS else
                                        "publisher_page" if query in INDEXES else "publisher_feed")
            out.append(row)

    if query in PAPERS or query == WIRE:
        for link, title, raw, summary, doi in stories(query, read_url, target):
            record(raw, title, link, source, link, summary, doi)
        for row in out:
            row["date_evidence"] = "publisher_page"
        return out

    if query in SITEMAPS:
        for raw, title, link in publisher_news(query, read_url):
            if date_fields(raw,region).get("publication_date") != day:
                continue
            summary = ""
            # Some sitemaps refresh older headlines. Don't accept an older dated URL.
            if dated_path_conflict(link, day):
                continue
            if domain(link) in {"inquirer.com","bostonglobe.com"} and re.search(
                    r"\b(?:donations?|gifts?|grants?|institutes?|research (?:centers?|funding))\b",title,re.I):
                try:
                    page = publisher_page(read_url(link))
                    _, stamp, summary, _ = page.article_fields(link)
                    if stamp and date_fields(stamp,region).get("publication_date") != day:
                        continue
                except (OSError,ValueError):
                    pass
            record(raw, title, link, source, query, summary)
        return out

    if query in INDEXES:
        for link, title, raw, summary, doi in articles(query, read_url, target):
            record(raw, title, link, source, link, summary, doi)
        return out

    if direct:
        url = query
    else:
        # The search index interprets date bounds independently of the source timezone.
        # Retrieve a margin, then admit only the exact publication day in record().
        en = region == "美国"
        sports = " -sports -athletics -football -basketball -NCAA -playoffs" if en else ""
        search = f"{query}{sports} after:{target - dt.timedelta(days=1)} before:{target + dt.timedelta(days=2)}"
        args = {"q": search, "hl": "en-US" if en else "zh-CN", "gl": "US" if en else "CN",
                "ceid": "US:en" if en else "CN:zh-Hans"}
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(args)
    try:
        payload = read_url(url, since if direct else None)
        if not payload:
            return out
        root = ET.fromstring(payload)
        if root.tag.split("}")[-1].lower() not in ("rss", "feed", "rdf"):
            raise ValueError("Not a news feed")
    except (OSError, ValueError, ET.ParseError) as error:
        # Campus domains are also queried independently. Surface a broken direct feed.
        if not direct or region == "美国" and (".edu" in query or domain(query) in SCIENCE_HOSTS):
            raise
        print("Feed fallback:", source, str(error)[:90])
        fallback_host = urllib.parse.urlsplit(url).hostname
        return collect((region, source, "site:" + fallback_host), None, until)

    deadline = time.monotonic() + 32
    for item in [*root.findall(".//item"), *root.findall(".//"+RDF+"item"), *root.findall(".//"+ATOM+"entry")]:
        raw = item.findtext("pubDate") or item.findtext(ATOM+"published") or item.findtext(DC+"date")
        if date_fields(raw, region).get("publication_date") != day:
            continue
        title = item.findtext("title") or item.findtext(ATOM+"title") or item.findtext(RDF+"title") or ""
        publisher = source if direct else item.findtext("source")
        if not publisher:
            continue
        node = item.find("source")
        publisher_url = url if direct else node.get("url", "") if node is not None else ""
        link = item.findtext("link") or item.findtext(RDF+"link") or next(
            (n.get("href", "") for n in item.findall(ATOM+"link") if n.get("rel", "alternate") == "alternate"), "")
        if direct and dated_path_conflict(link, day):
            continue
        before = len(out)
        record(raw, title, link, publisher, publisher_url, extract(item, clean_title(title, publisher), publisher))
        if direct and domain(query) in SCIENCE_HOSTS and len(out) > before and time.monotonic() < deadline:
            try:
                check_research(out[-1], read_url, date_fields)
            except (OSError, ValueError) as error:
                print("Research source unavailable", source, type(error).__name__)
    return out
