import datetime as dt, re, urllib.request, urllib.parse, urllib.error, time, random, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
from scripts.deduplicate import clean_title
from scripts.summarize import extract
from scripts.relevance import hard_exclusion
tz=ZoneInfo('America/New_York')
def read_feed(req):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req,timeout=20) as response:
                return ET.fromstring(response.read(3_000_000))
        except (urllib.error.HTTPError,urllib.error.URLError,TimeoutError) as exc:
            code=getattr(exc,"code",None)
            if attempt==2 or (code is not None and code not in (429,500,502,503,504)): raise
            time.sleep(1.5*(2**attempt)+random.random())
    raise RuntimeError("feed retry exhausted")

def collect(s, since=None, until=None, lookback_hours=24):
    until=until or dt.datetime.now(tz)
    today=until.astimezone(tz).date()
    region,source,q=s
    en=region=="美国"
    local_tz=tz if en else ZoneInfo("Asia/Shanghai")
    args={"q":q+(" -sports -athletics -football -basketball -NCAA -playoffs" if en else "")+(" when:4d" if lookback_hours>24 else " when:2d"),"hl":"en-US" if en else "zh-CN","gl":"US" if en else "CN","ceid":"US:en" if en else "CN:zh-Hans"}
    direct=q.startswith("https://")
    url=q if direct else "https://news.google.com/rss/search?"+urllib.parse.urlencode(args)
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    try:
        root=read_feed(req)
        if root.tag.split("}")[-1].lower() not in ("rss","feed","rdf"): raise ValueError("Not a news feed")
    except (OSError,ValueError,ET.ParseError) as exc:
        if not direct: raise
        domain=urllib.parse.urlsplit(url).hostname
        print("Direct feed fallback:",source,str(exc)[:100])
        query="site:"+domain+" (president OR provost OR chancellor OR research OR breakthrough OR award OR policy)" if en else "site:"+domain+" (校长 OR 院士 OR 重大 OR 突破 OR 政策)"
        return collect((region,source,query),since,until,lookback_hours)
    out=[]
    for item in root.findall(".//item")+root.findall(".//{http://www.w3.org/2005/Atom}entry"):
        atom="{http://www.w3.org/2005/Atom}"
        raw=item.findtext("pubDate") or item.findtext(atom+"published") or item.findtext(atom+"updated")
        try:
            try: pub=parsedate_to_datetime(raw)
            except (TypeError,ValueError): pub=dt.datetime.fromisoformat(raw.replace("Z","+00:00"))
            if pub.tzinfo is None: continue
            pub=pub.astimezone(tz)
        except Exception: continue
        if pub < until - dt.timedelta(hours=lookback_hours) or pub>until or (since is not None and pub<=since): continue
        title=item.findtext("title") or item.findtext(atom+"title") or ""
        publisher=source if direct else item.findtext("source")
        if not publisher: continue
        source_url=url if direct else (item.find("source").get("url","") if item.find("source") is not None else "")
        title=clean_title(title,publisher)
        summary=extract(item,title,publisher)
        link=item.findtext("link")
        if not link:
            node=item.find(atom+"link")
            link=node.get("href","") if node is not None else ""
        if not link.startswith(("https://","http://")): continue
        if not title or hard_exclusion(dict(title=title,source=publisher,url=link,region=region)) or re.search(r"校园活动",title): continue
        personnel=bool(re.search(r"appoint|named president|provost|chancellor|任命|履新|校长|院长",title,re.I))
        policy=bool(re.search(r"policy|regulation|legislation|federal funding|政策|教育部|规定|条例",title,re.I))
        score=3*personnel+3*policy+2*bool(re.search(r"research|funding|award|科研|院士|重大|突破",title,re.I))
        out.append(dict(title=title,source=publisher,source_url=source_url,url=link,edition_date=str(today),published=pub.strftime("%Y-%m-%d %H:%M"),published_at=pub.isoformat(),publication_date=pub.astimezone(local_tz).date().isoformat(),region=region,lookback_hours=lookback_hours,category="人事变动" if personnel else "教育政策" if policy else "教育要闻",summary=summary,summary_kind="source_excerpt" if summary else "unavailable",score=score))
    return out
