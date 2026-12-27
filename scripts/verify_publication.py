"""Match indexed headlines to a dated original before they may enter an edition."""
import concurrent.futures
import urllib.parse
import xml.etree.ElementTree as ET

from scripts.deduplicate import clean_title, similar
from scripts.fetch import date_fields, read_url
from scripts.newsrooms import publisher_page


def publisher_host(url):
    return (urllib.parse.urlsplit(url or "").hostname or "").lower().removeprefix("www.")


def original_link(link, publisher):
    parts = urllib.parse.urlsplit(link)
    if publisher_host(link) in {"bing.com", "cn.bing.com"}:
        link = urllib.parse.parse_qs(parts.query).get("url", [""])[0]
    parts = urllib.parse.urlsplit(link)
    host = publisher_host(link)
    if parts.scheme in {"https", "http"} and publisher and (host == publisher or host.endswith("." + publisher)):
        return link
    return ""


def confirm(row, day):
    publisher = publisher_host(row.get("source_url"))
    if not publisher or "." not in publisher:
        return None
    en = row["region"] == "美国"
    query = {"q": "site:" + publisher + " " + row["title"][:145], "format": "rss",
             "setlang": "en-us" if en else "zh-cn"}
    root = ET.fromstring(read_url("https://www.bing.com/news/search?" + urllib.parse.urlencode(query)))
    for item in root.findall(".//item")[:6]:
        headline = clean_title(item.findtext("title") or "", row["source"])
        if not similar(row["title"], headline):
            continue
        url = original_link(item.findtext("link") or "", publisher)
        if not url:
            continue
        page = publisher_page(read_url(url))
        title, raw, summary, doi = page.article_fields()
        if not isinstance(title, str) or not similar(row["title"], clean_title(title, row["source"])):
            continue
        dates = date_fields(raw, row["region"]) if isinstance(raw, str) else {}
        if dates.get("publication_date") != day.isoformat():
            continue
        verified = {**row, **dates, "url": url, "date_evidence": "publisher_page"}
        if not dates.get("published_at"):
            verified.pop("published_at", None)
        if isinstance(summary, str) and summary and not verified.get("summary"):
            verified.update(summary=summary, summary_kind="source_excerpt")
        if doi:
            verified["research_doi"] = doi.lower()
        return verified
    return None


def verify_index_rows(rows, day, known, stats=None):
    direct, pending = [], {}
    for row in rows:
        if publisher_host(row.get("url")) != "news.google.com":
            direct.append(row)
        elif row["score"] >= 0:
            pending.setdefault((row.get("source_url"), row["title"]), row)
    # A dated edition already has a verified copy of many of these headlines.
    known_titles = {r["title"] for r in [*known, *direct] if publisher_host(r.get("url")) != "news.google.com"}
    items = [row for row in pending.values() if row["title"] not in known_titles]
    unverified = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(confirm, row, day): row for row in items}
        for future in concurrent.futures.as_completed(futures):
            try:
                verified = future.result()
            except (OSError, ValueError, ET.ParseError):
                verified = None
            if stats is not None:
                region = futures[future]["region"]
                stage = "confirmed_index_titles" if verified else "unconfirmed_index_titles"
                stats[region][stage] += 1
            if verified:
                direct.append(verified)
            else:
                unverified += 1
    return direct, unverified
