"""Read the publisher's dated article pages from a small set of official news indexes."""
import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

# The path expressions select story links and exclude section, event and search pages.
INDEXES = {
    "https://www.bu.edu/today/": r"/articles/\d{4}/[\w-]+/?",
    "https://news.pku.edu.cn/": r"/info/\d+/\d+\.htm",
    "https://news.pku.edu.cn/xsky.htm": r"/info/\d+/\d+\.htm",
    "https://news.sciencenet.cn/": r"/htmlnews/\d{4}/\d{1,2}/\d+\.shtm",
    "https://news.nankai.edu.cn/zhxw/index.shtml": r"/zhxw/system/\d{4}/\d{2}/\d{2}/\d+\.shtml",
    "https://www.moe.gov.cn/jyb_xwfb/gzdt_gzdt/": r"/jyb_xwfb/(?:gzdt_gzdt|s271)/\d{6}/t\d{8}_\d+\.html",
    "https://hms.harvard.edu/news/search": r"/news/[\w-]+-[\w-]+/?",
    "https://www.princeton.edu/news": r"/news/\d{4}/\d{2}/\d{2}/[\w-]+/?",
    "https://news.columbia.edu/content/all-news": r"/news/[\w-]+-[\w-]+/?",
    "https://home.dartmouth.edu/news": r"/news/\d{4}/\d{2}/[\w-]+/?",
    "https://penntoday.upenn.edu/": r"/news/[\w-]+-[\w-]+/?",
    "https://www.brown.edu/news": r"/news/\d{4}-\d{2}-\d{2}/[\w-]+/?",
    "https://news.cornell.edu/": r"/stories/\d{4}/\d{2}/[\w-]+/?",
}


class Page(HTMLParser):
    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.meta = {}
        self.ld = []
        self.ld_buffer = None
        self.heading = []
        self.in_heading = False
        self.doc_title = []
        self.in_title = False
        self.public_time = ""
        self.byline_date = ""
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "meta":
            key = (a.get("property") or a.get("name") or a.get("itemprop", "")).lower()
            if a.get("content"):
                self.meta.setdefault(key, a["content"])
        elif tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self.ld_buffer = []
        elif tag == "h1":
            self.in_heading = True
        elif tag == "title":
            self.in_title = True
        elif tag == "time" and a.get("datetime"):
            role = " ".join(a.get(k, "") for k in ("itemprop", "property", "class")).lower()
            if any(p in role for p in ("datepublished", "datecreated", "date-published", "published")) and "modif" not in role:
                self.public_time = a["datetime"]

    def handle_data(self, value):
        if self.ld_buffer is not None:
            self.ld_buffer.append(value)
        if self.in_heading:
            self.heading.append(value)
        if self.in_title:
            self.doc_title.append(value)
        stamp = re.search(r"(?:发布日期|发布时间|发稿时间|发表时间)\s*[：:]\s*(\d{4})[-年/](\d{1,2})[-月/](\d{1,2})", value)
        if stamp:
            self.byline_date = "-".join([stamp[1], stamp[2].zfill(2), stamp[3].zfill(2)])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "h1":
            self.in_heading = False
        if tag == "script" and self.ld_buffer is not None:
            try:
                self.ld.append(json.loads("".join(self.ld_buffer)))
            except ValueError:
                pass
            self.ld_buffer = None

    def article_fields(self):
        pending = list(self.ld)
        schema = {}
        while pending:
            node = pending.pop()
            if isinstance(node, list):
                pending.extend(node)
            elif isinstance(node, dict):
                kind = node.get("@type", [])
                types = kind if isinstance(kind, list) else [kind]
                if any(str(t).split("/")[-1].endswith(("Article", "BlogPosting", "Report")) for t in types):
                    schema = node
                    break
                pending.extend(node.get("@graph", []))
        fallback = re.sub(r"(?:—新闻—科学网|-北京大学新闻网)$", "", "".join(self.doc_title).strip())
        title = "".join(self.heading).strip() or schema.get("headline") or self.meta.get("og:title") or fallback
        date = (self.meta.get("article:published_time") or schema.get("datePublished")
                or self.meta.get("datepublished") or self.meta.get("citation_publication_date")
                or self.meta.get("publishdate") or self.meta.get("pubdate") or self.meta.get("publishdateformat")
                or self.meta.get("articlepublishdate") or self.public_time or self.byline_date)
        summary = self.meta.get("og:description") or schema.get("description") or self.meta.get("description", "")
        dois = {urlsplit(link).path.strip("/") for link in self.links
                if urlsplit(link).hostname in {"doi.org", "dx.doi.org"} and urlsplit(link).path.startswith("/10.")}
        return title, date, summary, next(iter(dois)) if len(dois) == 1 else ""


def publisher_page(doc):
    encoding = "gb18030" if re.search(br"charset\s*=\s*[\"']?(?:gb2312|gbk|gb18030)", doc[:7000], re.I) else "utf-8"
    return Page(doc.decode(encoding, "replace"))


def articles(index_url, read, target):
    index = publisher_page(read(index_url))
    paths = INDEXES[index_url]
    urls = []
    for href in index.links:
        parsed = urlsplit(urljoin(index_url, href))
        if parsed.scheme not in ("https", "http") or parsed.hostname != urlsplit(index_url).hostname or not re.fullmatch(paths, parsed.path):
            continue
        # On archives that encode the complete original date in story URLs, avoid stale detail requests.
        dated = re.search(r"/(\d{4})[-/](\d{2})[-/](\d{2})/", parsed.path)
        if dated and "-".join(dated.groups()) != target.isoformat():
            continue
        url = parsed._replace(query="", fragment="").geturl()
        if url not in urls:
            urls.append(url)
    failures = []
    for url in urls[:16]:
        try:
            page = publisher_page(read(url))
        except (OSError, ValueError) as error:
            failures.append(str(error))
            continue
        title, date, summary, doi = page.article_fields()
        if isinstance(title, str) and isinstance(date, str):
            yield url, title, date, summary if isinstance(summary, str) else "", doi
    if urls and len(failures) == min(len(urls), 16):
        raise OSError("Could not read article pages: " + failures[0])
