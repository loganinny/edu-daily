import re, difflib, unicodedata
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
def clean_title(t, source=""):
    t=" ".join(unicodedata.normalize("NFKC",t).split())
    # Desktop and mobile headlines can both appear in the same HTML response.
    # Apply this to retained items as well as new rows, before event matching.
    midpoint=len(t)//2
    if midpoint >= 10:
        first=t[:midpoint]
        if t[midpoint:].strip()==first:
            t=first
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
# Obituaries: identify the person, not the wording. Extract only a name
# immediately adjacent to an academic title or a clearly marked obituary.
_CN_SURNAMES = r"(?:欧阳|司马|上官|诸葛|东方|皇甫|尉迟|公孙|慕容|令狐|司徒|司空|[赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳鲍史唐费薛雷贺倪汤滕殷罗毕郝安常傅皮齐康伍余元顾孟平黄和穆萧尹姚邵汪祁毛禹狄米贝明臧计伏成戴谈宋茅庞熊纪舒屈项祝董梁杜阮蓝闵席季麻强贾路娄危江童颜郭梅盛林刁钟徐邱骆高夏蔡田胡凌霍虞万支柯管卢莫经房裘缪丁宣邓洪包裴陆荣翁荀羊甄封家芮储靳汲邴糜松井段富巫乌焦巴弓牧山谷车侯全班仰秋仲伊宫宁仇甘韶厉武祖刘景詹束龙叶幸司郜黎薄印宿白怀蒲邰从鄂索赖卓蔺屠蒙乔阴胥翟闻寇贡劳逄姬申扶堵冉宰郦雍郤璩桑桂濮牛寿通边扈燕浦尚温庄晏柴瞿阎连习艾鱼容向古易慎廖庾终暨居衡步都耿满弘匡国文寇广禄阙东欧利师巩聂晁勾敖冷辛阚简饶曾沙鞠须丰关蒯相查后荆红游竺权盖益桓公牟佟])"
_ROLE = r"(?:院士|教授|研究员|校长|副校长|教育家|科学家|专家|学者|泰斗|奠基人|先生|同志|博士)"
_DEATH = r"(?:不幸)?(?:因病|于今日|于近日|于日前)?(?:逝世|去世|辞世|病逝|离世|仙逝)"
_NAME = _CN_SURNAMES + r"[\u4e00-\u9fff]{1,3}?"
def obituary_person(n):
    title=unicodedata.normalize("NFKC",n.get("title",""))
    # Anniversaries / later memorial ceremonies are not death announcements.
    if re.search(r"周年|纪念日|追思会|追悼会|告别仪式|纪念馆",title) or not re.search(_DEATH,title):
        return ""
    patterns=[
      _ROLE+r"[、,:!！\s]*("+_NAME+r")(?:"+_ROLE+r")?[、,:!！\s]*"+_DEATH,
      r"(?:^|[、,:!！|\s])("+_NAME+r")"+_ROLE+r"[、,:!！\s]*"+_DEATH,
      r"(?:讣告|痛别|沉痛悼念|沉痛哀悼)[、,:!！\s]*("+_NAME+r")(?:"+_ROLE+r")?[、,:!！\s]*"+_DEATH,
      r"("+_NAME+r")"+_ROLE+r"[、,:!！\s]*"+_DEATH,
    ]
    for pattern in patterns:
        match=re.search(pattern,title)
        if match:
            person=match.group(1)
            if not re.search(r"大学|学院|院士|教授|专家|校长|研究|我国|中国|著名",person):
                return person
    return ""

def event_key(n):
    person=obituary_person(n)
    if person:return "cn-obituary:"+person
    text=n.get("title","")+" "+n.get("summary","")
    if re.search(r"学位\s*[+＋]\s*(?:急需高层次人才培养)?专项",text) and re.search(
            r"试行|管理办法|培养专项|试点实施|项目制|协同育人",text):
        return "cn-degree-plus-guidelines:" + str(n.get("publication_date",""))
    if re.search(r"college sports|Protect College Sports Act",n.get("title",""),re.I) and re.search(r"Senate|Congress|Trump",n.get("title",""),re.I):return "us-college-sports-act"
    if re.search(r"超导",text) and re.search(r"吉林大学|jlu\.edu\.cn",text+" "+n.get("source","")+" "+n.get("source_url",""),re.I) and re.search(r"Nature|自然|MIT科技评论",text,re.I) and re.search(r"2026-12-(?:17|18|19|20|21)",n.get("published","")):return "jlu-high-temperature-superconductivity-2026-12"
    if re.search(r"核光钟",text) and re.search(r"物理世界|年度物理突破",text) and re.search(r"清华",text):return "tsinghua-physics-world-optical-clock"
    if (re.search(r"高校思想政治工作|高校思政工作",text) and re.search(r"习近平|全国高校思想政治工作会议",text)) or (re.search(r"习近平总书记重要指示",text) and re.search(r"思政引领力|立德树人",text) and re.search(r"高校|教育战线",text)): return "cn-national-university-ideological-education"
    if re.search(r"科学[》\)]|Science|《科学》",text,re.I) and re.search(r"十大.*突破|年度.*突破|头号突破|breakthrough of the year",text,re.I):return "science-annual-breakthrough"
    if re.search(r"笼目量子磁体|笼目反铁磁体",text) and re.search(r"5\s*/\s*9",text):return "kagome-magnet-5-9"
    if re.search(r"Abra(?: K\.)? Bush|(?:IU Bloomington|Indiana University).*Reingold|David Reingold|Reingold.*(?:chancellor|Jacobs)",text,re.I) and re.search(r"chancellor|校长",text,re.I):return "iu-bloomington-chancellor-transition-2026-12"
    if re.search(r"Harvard|哈佛",text,re.I) and re.search(r"foreign students|international students|foreign nationals|国际学生|外国学生",text,re.I) and re.search(r"appeals court|court.*(?:setback|ban)|case.*dismiss|dismiss.*case|上诉法院|禁令",text,re.I): return "harvard-foreign-students-appeal"
    if re.search(r"分子筛",text) and re.search(r"原子尺度|吸附|极微观",text):return "molecular-sieve-atomic-adsorption"
    if re.search(r"超导.*单光子|单光子.*超导",text) and re.search(r"探测|计数",text):return "superconducting-single-photon-detection"
    return ""
def same_story(a,b):
    if a.get("research_doi") and a["research_doi"] == b.get("research_doi"):
        return True
    for one, other in ((a, b), (b, a)):
        if other.get("url") and any(canonical(link.get("url")) == canonical(other["url"])
                                    for link in one.get("related_sources", [])):
            return True
    pa,pb=obituary_person(a),obituary_person(b)
    url=canonical(a.get("url"))
    if url and url==canonical(b.get("url")):return True
    if pa and pb:return pa==pb
    if pa or pb:
        other=b if pa else a
        t=other.get("title","")
        if (pa or pb) in t and re.search(_DEATH,t) and not re.search(r"周年|纪念日|追思会|追悼会|告别仪式|纪念馆",t):return True
    key=event_key(a)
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
    headline=n.get("title","")
    # Prefer substantive reporting to emotional teaser titles for obituaries.
    detail=bool(obituary_person(n) and re.search(r"中国(?:工程|科学)院|专家|享年|大学|教授",headline))
    return (bool(n.get("editor_verified")),primary(n),direct,bool(n.get("summary")),detail,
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
