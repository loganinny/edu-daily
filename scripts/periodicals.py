"""Read China education coverage directly from dated issues and rolling news lists."""
import re
import time
from urllib.parse import urljoin, urlsplit

from scripts.newsrooms import publisher_page

PAPERS = {"https://epaper.gmw.cn/gmrb/html/": "光明日报",
          "https://paper.people.com.cn/rmrb/pc/": "人民日报"}
WIRE = "https://www.chinanews.com.cn/scroll-news/news1.html"

TOPICS = re.compile(r"大学|高校|学位|科学家|高等教育|本科|院士|教育部|研究生|博士|科研|留学|"
                    r"研究院|科学院|研究所|工程院|科技成果|技术转移|人才培养|教授|科研院所|研究团队|"
                    r"实验室|科技人才|科技奖|重大突破|全球首|世界首|我国首|中外合作办学")


def issue_links(root, day, read):
    """Use the table of contents for discovery. The detail imprint is mandatory."""
    base = root + 'layout/' + day.strftime('%Y%m/%d/')
    first = base + 'node_01.html'
    index = publisher_page(read(first))
    sections = {first: ''}
    for href, label in index.anchors:
        url = urljoin(first, href).split('#')[0]
        if re.fullmatch(re.escape(base) + r'node_\d{2,3}\.html', url) and not re.search(
                r'广告|公示|公告|副刊|摄影|体育|美术', label):
            sections[url] = label

    def order(link):
        label = sections[link]
        return 0 if re.search('教|科|人才|要闻|综合', label) or link == first else 1

    prefix = root + 'content/' + day.strftime('%Y%m/%d/')
    found = {}
    deadline = time.monotonic() + 34
    failures = 0
    for link in sorted(sections, key=order)[:18]:
        if time.monotonic() >= deadline:
            break
        try:
            page = index if link == first else publisher_page(read(link))
        except (OSError, ValueError):
            failures += 1
            continue
        for href, label in page.anchors:
            url = urljoin(link, href).split('#')[0]
            if (re.fullmatch(re.escape(prefix) + r'content_[\d_]+\.html', url)
                    and label and len(label) > len(found.get(url, ''))):
                found[url] = label
    if not found:
        raise ValueError("No dated article links in newspaper issue")
    if failures:
        print("Newspaper sections unavailable", PAPERS[root], failures)
    return [(url, title) for url, title in found.items() if TOPICS.search(title)]


def wire_links(day, read):
    # An ET edition can be over 36 hours behind the top of the Beijing rolling list.
    found = {}
    days = set()
    for i in range(1, 11):
        link = urljoin(WIRE, f'news{i}.html')
        try:
            page = publisher_page(read(link))
        except (OSError, ValueError):
            if i == 1:
                raise
            break
        dates = set()
        for href, label in page.anchors:
            parsed = urlsplit(urljoin(link, href))
            if parsed.netloc != urlsplit(WIRE).netloc:
                continue
            match = re.fullmatch(r'/[a-z]+/(\d{4}/\d\d-\d\d)/\d+\.shtml', parsed.path)
            if not match:
                continue
            dates.add(match[1])
            if match[1] == day.strftime('%Y/%m-%d') and TOPICS.search(label):
                found['https://' + parsed.netloc + parsed.path] = label
        days.update(dates)
        if dates and max(dates) < day.strftime('%Y/%m-%d'):
            break
    if not days or min(days) > day.strftime('%Y/%m-%d'):
        raise ValueError('Rolling news list did not reach publication day')
    return list(found.items())


def stories(root, read, day):
    links = wire_links(day, read) if root == WIRE else issue_links(root, day, read)
    verified = 0
    deadline = time.monotonic() + 38
    errors = []
    for link, label in links[:28]:
        if time.monotonic() >= deadline:
            break
        try:
            page = publisher_page(read(link))
        except (OSError, ValueError) as error:
            errors.append(str(error)[:65])
            continue
        title, stamp, summary, doi = page.article_fields(link)
        if root in PAPERS:
            text = ' '.join(page.text)
            imprint = re.search(r'《\s*' + PAPERS[root] +
                                r'\s*》\s*[（(]\s*(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*第?\s*\d+\s*版',text)
            if not imprint or tuple(map(int,imprint.groups())) != (day.year,day.month,day.day):
                continue
            if re.sub(r'\s+', '', label) not in re.sub(r'\s+', '', text):
                continue
            # Link to this issue's headline. Avoid copying article text or navigation.
            title, stamp, summary = label, day.isoformat(), ''
        if title and stamp:
            verified += 1
            yield link, title, stamp, summary, doi
    if links and not verified:
        raise ValueError("No verifiable article mastheads for this issue" + (": "+errors[0] if errors else ""))
