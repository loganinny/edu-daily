import concurrent.futures, datetime as dt, json, re, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo
from pathlib import Path
from email.utils import parsedate_to_datetime
tz=ZoneInfo("America/New_York")
now=dt.datetime.now(tz)
today=now.date()
sources=[
("中国","高等教育","site:moe.gov.cn OR site:gov.cn 高校"),
("中国","高校新闻","site:news.cn OR site:people.com.cn OR site:gmw.cn 高校"),
("中国","高校人事","大学 校长 任命 OR 院士"),
("中国","高校科研","清华 OR 北大 OR 复旦 OR 浙大 OR 上海交大 OR 南京大学 重大 科研"),
("美国","Inside Higher Ed","site:insidehighered.com"),
("美国","Chronicle","site:chronicle.com higher education"),
("美国","Higher Ed Dive","site:highereddive.com"),
("美国","Education policy","site:ed.gov OR site:reuters.com university higher education"),
("美国","University news","site:mit.edu OR site:harvard.edu OR site:princeton.edu research university"),
("美国","University leadership","university president provost appointment higher education")]
def collect(s):
    region,source,q=s
    en=region=="美国"
    args={"q":q+" when:1d","hl":"en-US" if en else "zh-CN","gl":"US" if en else "CN","ceid":"US:en" if en else "CN:zh-Hans"}
    url="https://news.google.com/rss/search?"+urllib.parse.urlencode(args)
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=35) as r: root=ET.fromstring(r.read())
    out=[]
    for item in root.findall(".//item"):
        try: pub=parsedate_to_datetime(item.findtext("pubDate")).astimezone(tz)
        except Exception: continue
        if pub.date()!=today or pub.date()<dt.date(2026,12,18): continue
        title=item.findtext("title") or ""
        publisher=item.findtext("source") or source
        if title.endswith(" - "+publisher): title=title[:-len(publisher)-3]
        if not title or re.search(r"football|basketball|game recap|体育赛事|校园活动",title,re.I): continue
        personnel=bool(re.search(r"appoint|named president|provost|chancellor|任命|履新|校长|院长",title,re.I))
        policy=bool(re.search(r"policy|regulation|legislation|federal funding|政策|教育部|规定|条例",title,re.I))
        score=3*personnel+3*policy+2*bool(re.search(r"research|funding|award|科研|院士|重大|突破",title,re.I))
        out.append(dict(title=title,source=publisher,url=item.findtext("link"),published=pub.strftime("%Y-%m-%d %H:%M"),region=region,category="人事变动" if personnel else "教育政策" if policy else "教育要闻",summary="",score=score))
    return out
rows=[];success=0
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    futures=[pool.submit(collect,s) for s in sources]
    for f in concurrent.futures.as_completed(futures):
        try: rows.extend(f.result());success+=1
        except Exception as e: print("Feed error:",e)
if not success: raise SystemExit("All feeds failed; preserving existing edition")
p=Path("news.json")
old=json.loads(p.read_text()).get("articles",[]) if p.exists() else []
rows.extend(n for n in old if n["published"].startswith(str(today)))
unique={}
for n in sorted(rows,key=lambda n:(n.get("score",0),n["published"]),reverse=True):
    key=re.sub(r"[^\w]","",n["title"].lower())
    if key not in unique: unique[key]=n
p.write_text(json.dumps({"updated":now.strftime("%Y-%m-%d %H:%M ET"),"articles":list(unique.values())[:100]},ensure_ascii=False,indent=2))
