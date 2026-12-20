import re, difflib, unicodedata
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
def clean_title(t, source=""):
    t=unicodedata.normalize("NFKC",t).strip()
    for suffix in [source,"Newswise","EurekAlert!","EurekAlert","Phys.org","ScienceDaily"]:
        if suffix:
            t=re.sub(r"\s*(?:\||\s[-–—])\s*"+re.escape(suffix)+r"\s*$","",t,flags=re.I)
    return t.strip()
def norm(t):
    return re.sub(r"[^\w]","",t.casefold())
def canonical(url):
    p=urlsplit(url or "")
    return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path.rstrip("/"),urlencode(sorted((k,v) for k,v in parse_qsl(p.query) if not k.startswith("utm_") and k not in ("fbclid","gclid"))),""))
def primary(n):
    s=n.get("source","")
    host=(urlsplit(n.get("source_url") or n.get("url") or "").hostname or "").lower()
    if host.endswith((".edu",".edu.cn",".gov",".gov.cn")) or host in ("edu.cn","gov.cn"): return 4
    if re.search(r"Newswise|EurekAlert|Phys\.org|ScienceDaily",s,re.I): return 0
    if re.search(r"university|college|institute of technology|\.edu\b|大学|学院|教育部|White House",s,re.I): return 3
    if re.search(r"Reuters|Associated Press|New York Times|Washington Post|Wall Street Journal|Inside Higher Ed|Chronicle",s,re.I): return 2
    return 1
def similar(a,b):
    x,y=norm(a),norm(b)
    if x==y:return True
    if min(len(x),len(y))<(12 if re.search(r"[\u4e00-\u9fff]",a+b) else 35):return False
    if difflib.SequenceMatcher(None,x,y).ratio()>=.88:return True
    u,v=set(re.findall(r"\w+",a.casefold())),set(re.findall(r"\w+",b.casefold()))
    return len(u&v)>=7 and len(u&v)/max(1,len(u|v))>=.82
def event_key(n):
    text=n.get("title","")+" "+n.get("summary","")
    if re.search(r"college sports|Protect College Sports Act",n.get("title",""),re.I) and re.search(r"Senate|Congress|Trump",n.get("title",""),re.I):return "us-college-sports-act"
    if re.search(r"核光钟",text) and re.search(r"物理世界|年度物理突破",text) and re.search(r"清华",text):return "tsinghua-physics-world-optical-clock"
    if (re.search(r"高校思想政治工作|高校思政工作",text) and re.search(r"习近平|全国高校思想政治工作会议",text)) or (re.search(r"习近平总书记重要指示",text) and re.search(r"思政引领力|立德树人",text) and re.search(r"高校|教育战线",text)): return "cn-national-university-ideological-education"
    if re.search(r"科学[》\)]|Science|《科学》",text,re.I) and re.search(r"十大.*突破|年度.*突破|头号突破|breakthrough of the year",text,re.I):return "science-annual-breakthrough"
    if re.search(r"金国藩",text) and re.search(r"逝世|讣告|悼念",text):return "jin-guofan-obituary"
    if re.search(r"笼目量子磁体|笼目反铁磁体",text) and re.search(r"5\s*/\s*9",text):return "kagome-magnet-5-9"
    if re.search(r"Abra(?: K\.)? Bush|(?:IU Bloomington|Indiana University).*Reingold|David Reingold|Reingold.*(?:chancellor|Jacobs)",text,re.I) and re.search(r"chancellor|校长",text,re.I):return "iu-bloomington-chancellor-transition-2026-12"
    if re.search(r"Harvard|哈佛",text,re.I) and re.search(r"foreign students|international students|foreign nationals|国际学生|外国学生",text,re.I) and re.search(r"appeals court|court.*(?:setback|ban)|case.*dismiss|dismiss.*case|上诉法院|禁令",text,re.I): return "harvard-foreign-students-appeal"
    if re.search(r"分子筛",text) and re.search(r"原子尺度|吸附|极微观",text):return "molecular-sieve-atomic-adsorption"
    if re.search(r"超导.*单光子|单光子.*超导",text) and re.search(r"探测|计数",text):return "superconducting-single-photon-detection"
    return ""
def same_story(a,b):
    key=event_key(a)
    url=canonical(a.get("url"))
    return bool((key and key==event_key(b)) or (url and url==canonical(b.get("url"))) or (a.get("region")==b.get("region") and similar(a["title"],b["title"])))
def related(winner, other):
    links=[]
    seen={canonical(winner.get("url"))}
    for item in [*winner.get("related_sources",[]),{"source":other.get("source",""),"url":other.get("url","")},*other.get("related_sources",[])]:
        u=canonical(item.get("url"))
        if u and u not in seen and item.get("source") and item["source"]!=winner.get("source"):
            seen.add(u);links.append(item)
    return links[:4]

def winner_rank(n):
    direct=(urlsplit(n.get("url") or "").hostname or "") not in ("news.google.com","google.com")
    return (bool(n.get("editor_verified")),primary(n),direct,bool(n.get("summary")),
            n.get("published",""),n.get("url",""))

def merge(rows):
    out=[]
    for original in sorted(rows,key=winner_rank,reverse=True):
        n=original.copy()
        n["title"]=clean_title(n["title"],n.get("source",""))
        url=canonical(n.get("url"))
        hit=next((i for i,m in enumerate(out) if same_story(n,m)),None)
        if hit is None:out.append(n);continue
        m=out[hit]
        if winner_rank(n)>winner_rank(m):
            n["score"]=max(n["score"],m["score"])
            if not n.get("summary"):
                n["summary"]=m.get("summary","")
                if n["summary"]:n["summary_kind"]=m.get("summary_kind","source_excerpt")
            n["related_sources"]=related(n,m)
            out[hit]=n
        else:
            m["score"]=max(n["score"],m["score"])
            if not m.get("summary"):
                m["summary"]=n.get("summary","")
                if m["summary"]:m["summary_kind"]=n.get("summary_kind","source_excerpt")
            m["related_sources"]=related(m,n)
    return sorted(out,key=lambda n:(n["score"],primary(n),n["published"]),reverse=True)
