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
    host=(urlsplit(n.get("source_url") or "").hostname or "").lower()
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
def merge(rows):
    out=[]
    for n in rows:
        n["title"]=clean_title(n["title"],n.get("source",""))
        url=canonical(n.get("url"))
        hit=next((i for i,m in enumerate(out) if (url and url==canonical(m.get("url"))) or similar(n["title"],m["title"])),None)
        if hit is None:out.append(n);continue
        m=out[hit]
        if (bool(n.get("editor_verified")),primary(n))>(bool(m.get("editor_verified")),primary(m)):
            n["score"]=max(n["score"],m["score"])
            if not n.get("summary"):n["summary"]=m.get("summary","")
            out[hit]=n
        else:
            m["score"]=max(n["score"],m["score"])
            if not m.get("summary"):m["summary"]=n.get("summary","")
    return sorted(out,key=lambda n:(n["score"],primary(n),n["published"]),reverse=True)
