"""Read the publisher's dated article pages from a small set of official news indexes."""
import json
import re
import time
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

# The path expressions select story links and exclude section, event and search pages.
UNIVERSITY_STORY = r"/info/\d+/\d+\.htm[l]?"
INDEXES = {
    "https://info.shmtu.edu.cn/xwfb/list.htm": r"/\d{4}/\d{4}/c\d+a\d+/page\.htm",
    "https://www.ncu.edu.cn/": UNIVERSITY_STORY,
    "https://www.thepaper.cn/list_25487": r"/newsDetail_forward_\d+",
    "https://www.bjnews.com.cn/education": r"/detail/\d+\.html",
    "https://news.seu.edu.cn/": r"/\d{4}/\d{4}/c\d+a\d+/page\.htm",
    "https://news.nuist.edu.cn/": UNIVERSITY_STORY,
    "https://news.hnu.edu.cn/xw/zhxw.htm": UNIVERSITY_STORY,
    "https://news.hnu.edu.cn/": UNIVERSITY_STORY,
    "https://news8.cumtb.edu.cn/zhyw.htm": UNIVERSITY_STORY,
    "https://news.xmu.edu.cn/": UNIVERSITY_STORY,
    "https://neunews.neu.edu.cn/": UNIVERSITY_STORY,
    "https://news.hust.edu.cn/": UNIVERSITY_STORY,
    "https://news.tju.edu.cn/": UNIVERSITY_STORY,
    "https://sees.ecnu.edu.cn/main.htm": r"/[0-9a-f]{2}/[0-9a-f]{2}/c\d+a\d+/page\.htm",
    "https://www.ysu.edu.cn/index/xwdt/ydyw1.htm": r"/news/info/\d+/\d+\.htm",
    "https://news.nd.edu/": r"/news/[\w-]+/?",
    "https://news.uchicago.edu/": r"/story/[\w-]+/?",
    "https://today.duke.edu/": r"/\d{4}/\d\d/[\w-]+/?",
    "https://news.virginia.edu/": r"/content/[\w-]+/?",
    "https://today.ucsd.edu/": r"/story/[\w-]+/?",
    "https://www.pitt.edu/pittwire": r"/pittwire/(?:[\w-]+/)?[\w-]+-[\w-]+/?",
    "https://news.njit.edu/": r"/[\w-]+-[\w-]+-[\w-]+/?",
    "https://today.umd.edu/": r"/[\w-]+-[\w-]+-[\w-]+/?",
    "https://www.moe.gov.cn/jyb_xwfb/s5147/": r"/jyb_xwfb/s5147/\d{6}/t\d{8}_\d+\.html",
    "https://www.moe.gov.cn/jyb_xxgk/moe_1777/moe_1778/": r"/(?:[\w-]+/)+\d{6}/t\d{8}_\d+\.html",
    "https://www.eol.cn/news/yaowen/": r"/news/(?:[\w-]+/)+\d{6}/t\d{8}_\d+\.shtml",
    "https://www.chinanews.com.cn/edu/": r"/[a-z]+/\d{4}/\d\d-\d\d/\d+\.shtml",
    "https://www.cas.cn/syky/": r"/(?:syky|kyjz|sydt|cm|yjsjy)/(?:[\w-]+/)*\d{6}/t\d{8}_\d+\.shtml",
    "https://news.nankai.edu.cn/ywsd/index.shtml": r"/ywsd/system/\d{4}/\d{2}/\d{2}/\d+\.shtml",
    "https://news.sjtu.edu.cn/": r"/(?:jdyw|kydt|jdxw|mtjj)/\d{8}/\d+\.html",
    "https://news.fudan.edu.cn/": r"/\d{4}/\d{4}/c\d+a\d+/page\.htm",
    "https://news.ruc.edu.cn/": r"/\d{12,}\.html",

    "https://news.ustc.edu.cn/": UNIVERSITY_STORY,
    "https://news.buaa.edu.cn/": UNIVERSITY_STORY,
    "https://news.xjtu.edu.cn/": UNIVERSITY_STORY,
    "https://www.view.sdu.edu.cn/": UNIVERSITY_STORY,
    "https://news.whu.edu.cn/": UNIVERSITY_STORY,
    "https://www.nju.edu.cn/": UNIVERSITY_STORY,
    "https://news.mit.edu/": r"/\d{4}/[\w-]+-\d{4}",
    "https://www.rutgers.edu/news": r"/news/[\w-]+-[\w-]+/?",
    "https://www.psu.edu/news": r"/news/[\w-]+/story/[\w-]+/?",
    "https://news.yale.edu/": r"/\d{4}/\d{2}/\d{2}/[\w-]+/?",
    "https://www.insidehighered.com/news": r"/news/(?:[\w-]+/)*\d{4}/\d{2}/\d{2}/[\w-]+/?",
    "https://www.bu.edu/today/": r"/articles/\d{4}/[\w-]+/?",
    "https://news.pku.edu.cn/": r"/info/\d+/\d+\.htm",
    "https://news.pku.edu.cn/xsky.htm": r"/info/\d+/\d+\.htm",
    "https://news.sciencenet.cn/": r"/htmlnews/\d{4}/\d{1,2}/\d+\.shtm",
    "https://news.nankai.edu.cn/zhxw/index.shtml": r"/zhxw/system/\d{4}/\d{2}/\d{2}/\d+\.shtml",
    "https://www.moe.gov.cn/jyb_xwfb/gzdt_gzdt/": r"/jyb_xwfb/(?:gzdt_gzdt/)?(?:s\d+/)?\d{6}/t\d{8}_\d+\.html",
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
        self.anchors = []
        self.anchor = None
        self.meta = {}
        self.ld = []
        self.ld_buffer = None
        self.heading = []
        self.paragraphs = []
        self.paragraph = None
        self.text = []
        self.in_heading = False
        self.doc_title = []
        self.in_title = False
        self.public_time = ""
        self.time_tags = []
        self.byline_date = ""
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
            self.anchor = (a["href"], [])
        elif tag == "meta":
            key = (a.get("property") or a.get("name") or a.get("itemprop", "")).lower()
            if a.get("content"):
                self.meta.setdefault(key, a["content"])
        elif tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self.ld_buffer = []
        elif tag == "p":
            self.paragraph = []
        elif tag == "h1":
            self.in_heading = True
        elif tag == "title":
            self.in_title = True
        elif tag == "time" and a.get("datetime"):
            role = " ".join(a.get(k, "") for k in ("itemprop", "property", "class")).lower()
            if not re.search("modif|updat|revis|event|enddate|startdate",role):
                if any(p in role for p in ("datepublished", "date-published", "published", "pubdate", "post-date", "publish-date")):
                    self.public_time = self.public_time or a["datetime"]
                self.time_tags.append(a["datetime"])

    def handle_data(self, value):
        if self.anchor is not None:
            self.anchor[1].append(value)
        if self.ld_buffer is not None:
            self.ld_buffer.append(value)
        if self.paragraph is not None:
            self.paragraph.append(value)
        if self.ld_buffer is None and len(self.text) < 500 and value.strip() and len(value) < 180:
            self.text.append(value.strip())
        if self.in_heading:
            self.heading.append(value)
        if self.in_title:
            self.doc_title.append(value)
        stamp = re.search(r"(?:发布日期|发布时间|发稿时间|发表时间)\s*[：:]\s*(\d{4})[-年/](\d{1,2})[-月/](\d{1,2})", value)
        if stamp and not self.byline_date:
            self.byline_date = "-".join([stamp[1], stamp[2].zfill(2), stamp[3].zfill(2)])

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            href, parts = self.anchor
            self.anchors.append((href, " ".join("".join(parts).split())))
            self.anchor = None
        if tag == "p" and self.paragraph is not None:
            self.paragraphs.append("".join(self.paragraph))
            self.paragraph = None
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

    def local_byline(self, url):
        """Restricted templates for publishers that use an unlabeled date in the masthead."""
        host = urlsplit(url).hostname
        text = " ".join(self.text)
        if host in {"today.duke.edu","www.pitt.edu","today.ucsd.edu","news.njit.edu"}:
            if len(self.time_tags) == 1 and not re.search(r"\b(?:updated|last modified)\b",text,re.I):
                return self.time_tags[0]
        if host in {"www.chinanews.com.cn", "www.thepaper.cn"}:
            stamp = re.search(r"(?<![\d-])(20\d\d[-年]\d\d[-月]\d\d日?)\s+\d\d?:\d\d(?::\d\d)?\s*来\s*源\s*[：:]", text)
            if stamp and not re.search(r"更新|修改|修订", text[max(0,stamp.start()-8):stamp.start()]):
                return stamp[1]
        if host == "www.ncu.edu.cn":
            stamp = re.search(r"作者\s*[：:].{1,75}?时间\s*[：:]\s*(20\d\d-\d\d-\d\d)",text)
            if stamp and not re.search("更新|修改",stamp[0]):
                return stamp[1]
        if host == "news.mit.edu":
            m = re.search(r"([A-Z][a-z]+ \d{1,2}, 20\d\d)\s+Press (?:Inquiries|Contact)", text)
            if m:
                try:
                    return datetime.strptime(m[1], "%B %d, %Y").date().isoformat()
                except ValueError:
                    return ""
        elif host in {"www.view.sdu.edu.cn", "news.xjtu.edu.cn", "news.ustc.edu.cn", "news.hust.edu.cn"}:
            m = re.search(r"(?:日期[：:]\s*)?(20\d\d[-年/]\d{1,2}[-月/]\d{1,2}日?)"
                          r"(?:\s+\d\d?:\d\d)?\s*(?:浏览量|点击数|浏览次数|浏览数|点击量|访问量)", text)
            if m and not re.search(r"更新|修改", text[max(0,m.start()-8):m.start()]):
                return m[1]
        if host in {"news.ustc.edu.cn","news.tju.edu.cn","neunews.neu.edu.cn"}:
            stamp = re.search(r"(?:时间|日期)\s*[：:]\s*(20\d\d[年./-]\d{1,2}[月./-]\d{1,2}日?)\s*(?:来源|作者|浏览|点击|供稿)",text)
            if stamp and not re.search(r"修改|更新",text[max(0,stamp.start()-6):stamp.start()]):
                return stamp[1]
        elif host == "www.ysu.edu.cn":
            heading = "".join(self.heading).strip()
            if len(heading) > 5:
                m = re.search(r"(20\d\d/\d{2}/\d{2})\s*" + re.escape(heading), text)
                if m:
                    return m[1]
        return ""

    def reprint_conflict(self, date):
        """Reject a later copy explicitly attributed to an earlier dated publication.

        Event dates in a report, or an unlabelled date elsewhere in the template,
        do not count as publication evidence.
        """
        if not isinstance(date,str):
            return False
        local = re.match(r"(20\d\d)[年./-](\d{1,2})[月./-](\d{1,2})", date)
        if not local:
            return False
        # Restrict the check to publisher credits and the beginning of the story.
        lead = " ".join(self.text)[:3800] + " " + " ".join(self.paragraphs[:5])[:800]
        credit = (r"(?:来源\s*[：:]\s*[^:：。]{1,32}?(?:日报|晚报|新闻网|教育报|新华社|客户端|报社)|"
                  r"《[^《》]{1,15}(?:报|刊)》|(?:原载于?|原文发布于|原文刊登于|首次发表于|原文发布时间)\s*[：:]?)")
        stamp = r"\s*[（(]?\s*(20\d\d)[年./-](\d{1,2})[月./-](\d{1,2})日?"
        for original in re.finditer(credit + stamp, lead):
            if tuple(map(int, original.groups())) < tuple(map(int, local.groups())):
                return True
        return False

    def article_fields(self, url=""):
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
                graph = node.get("@graph")
                if isinstance(graph, list):
                    pending.extend(graph)
        fallback = re.sub(r"(?:—新闻—科学网|-北京大学新闻网)$", "", "".join(self.doc_title).strip())
        heading = "".join(self.heading).strip()
        title = heading or schema.get("headline") or self.meta.get("og:title") or self.meta.get("articletitle") or fallback
        if isinstance(title, str):
            title = re.sub(r"(?:(?:-中国矿业大学\(北京\)\s*新闻网)+|-(?:南开要闻|综合新闻)-南开大学|[-_](?:[\u4e00-\u9fff]+大学)?新闻网|_交大要闻_上海交通大学新闻学术网| —教育在线)$", "", title).strip()
        if isinstance(title, str):
            title = re.sub(r"(?:-南昌大学|_.*_澎湃新闻-The Paper|\s*—\s*新京报|-中新网|-天际新闻网)$","",title).strip()
            if title and len(title) % 2 == 0 and title[:len(title)//2] == title[len(title)//2:]:
                title = title[:len(title)//2]
        text = " ".join(self.text)
        label = re.search(r"(?:发布日期|发布时间|发稿时间|发表时间|时间\s*\|)\s*[：:]?\s*(20\d\d)[年./-](\d\d?)[月./-](\d\d?)", text)
        if not self.byline_date and label:
            self.byline_date = "-".join([label[1], label[2].zfill(2), label[3].zfill(2)])
        date = (self.meta.get("article:published_time") or schema.get("datePublished")
                or self.meta.get("datepublished") or self.meta.get("citation_publication_date")
                or self.meta.get("publishdate") or self.meta.get("pubdate") or self.meta.get("publishdateformat")
                or self.meta.get("articlepublishdate") or self.meta.get("pubtime") or self.meta.get("dc.date.issued")
                or self.meta.get("publish_time") or self.meta.get("publication_date") or self.meta.get("publish_time_format")
                or self.public_time or self.byline_date or self.local_byline(url))
        if (urlsplit(url).hostname or "").endswith((".edu.cn",".gov.cn")) and self.reprint_conflict(date):
            date = ""
        summary = self.meta.get("og:description") or schema.get("description") or self.meta.get("description", "")
        if not isinstance(summary, str) or not summary.strip() or summary.strip() == title:
            summary = next((p for p in self.paragraphs if len(p.strip()) >= 40
                            and not re.search(r"版权所有|隐私政策|copyright|subscribe to|cookies|sign up for", p, re.I)), "")
        summary = re.sub(r"\s+", " ", summary).strip()
        if len(summary) > 220:
            summary = summary[:217] + "…"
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
    # Prioritize date-bearing paths. The article's own publication date is still required.
    def priority(url):
        path = urlsplit(url).path
        return 0 if any(x in path for x in (target.strftime("%Y%m%d"), target.strftime("%Y/%m%d/"),
                                             target.strftime("-%m%d"), target.strftime("%Y/%m-%d"))) else 1

    urls.sort(key=priority)
    if not urls:
        if not any(re.fullmatch(paths, urlsplit(urljoin(index_url, h)).path) for h in index.links):
            raise ValueError("No matching news links in publisher index")
        return
    failures = []
    dated = 0
    deadline = time.monotonic() + 28
    attempted = 0
    for url in urls[:16]:
        if time.monotonic() >= deadline or (not dated and len(failures) >= 3):
            break
        attempted += 1
        try:
            page = publisher_page(read(url))
        except (OSError, ValueError) as error:
            failures.append(str(error))
            continue
        title, date, summary, doi = page.article_fields(url)
        if isinstance(title, str) and isinstance(date, str) and date:
            dated += 1
            yield url, title, date, summary if isinstance(summary, str) else "", doi
    if len(failures) == attempted:
        raise OSError("Could not read article pages: " + failures[0])
    if not dated and attempted >= 3:
        raise ValueError("No publication metadata on publisher pages")
