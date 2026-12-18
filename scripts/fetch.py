import datetime as dt, re, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
from scripts.deduplicate import clean_title
from scripts.summarize import extract
tz=ZoneInfo('America/New_York')
def collect(s, since=None, until=None):
    until=until or dt.datetime.now(tz)
    today=until.astimezone(tz).date()
    region,source,q=s
    en=region=="美国"
    args={"q":q+" when:1d","hl":"en-US" if en else "zh-CN","gl":"US" if en else "CN","ceid":"US:en" if en else "CN:zh-Hans"}
    direct=q.startswith("https://")
    url=q if direct else "https://news.google.com/rss/search?"+urllib.parse.urlencode(args)
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=35) as r: root=ET.fromstring(r.read())
    out=[]
    for item in root.findall(".//item"):
        try: pub=parsedate_to_datetime(item.findtext("pubDate")).astimezone(tz)
        except Exception: continue
        if pub.date()!=today or pub>until or (since is not None and pub<=since): continue
        title=item.findtext("title") or ""
        publisher=source if direct else item.findtext("source") or source
        source_url=url if direct else (item.find("source").get("url","") if item.find("source") is not None else "")
        title=clean_title(title,publisher)
        summary=extract(item,title,publisher)
        if not title or re.search(r"football|basketball|game recap|体育赛事|校园活动",title,re.I): continue
        personnel=bool(re.search(r"appoint|named president|provost|chancellor|任命|履新|校长|院长",title,re.I))
        policy=bool(re.search(r"policy|regulation|legislation|federal funding|政策|教育部|规定|条例",title,re.I))
        score=3*personnel+3*policy+2*bool(re.search(r"research|funding|award|科研|院士|重大|突破",title,re.I))
        out.append(dict(title=title,source=publisher,source_url=source_url,url=item.findtext("link"),published=pub.strftime("%Y-%m-%d %H:%M"),published_at=pub.isoformat(),region=region,category="人事变动" if personnel else "教育政策" if policy else "教育要闻",summary=summary,score=score))
    return out
