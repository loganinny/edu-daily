import html, difflib, concurrent.futures, datetime as dt, json, re, urllib.request, urllib.parse, xml.etree.ElementTree as ET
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
("中国","高校科研","高校 全球首次 OR 世界首次 OR 国家科学技术奖"),
("中国","高层次人才","院士 OR 长江学者 OR 杰青 OR 千人计划 任命 OR 当选 OR 入选 OR 获奖"),
("中国","985高校领导","985 OR 清华大学 OR 北京大学 OR 复旦大学 OR 浙江大学 校长 OR 党委书记 任命 OR 履新"),
("美国","Inside Higher Ed","site:insidehighered.com"),
("美国","Wall Street Journal","site:wsj.com higher education OR university OR education secretary"),
("美国","New York Times","site:nytimes.com higher education OR university OR education secretary"),
("美国","Washington Post","site:washingtonpost.com higher education OR university OR education secretary"),
("美国","Reuters","site:reuters.com university OR higher education OR scientific breakthrough"),
("美国","Associated Press","site:apnews.com higher education OR university OR Nobel Prize"),
("美国","Science","site:science.org breakthrough OR discovery OR academy"),
("美国","Nature","site:nature.com breakthrough OR discovery OR academy"),
("美国","Federal official sources","site:whitehouse.gov OR site:ed.gov higher education OR university"),
("美国","Chronicle","site:chronicle.com higher education"),
("美国","Higher Ed Dive","site:highereddive.com"),
("美国","Education policy","site:ed.gov OR site:reuters.com university higher education"),
("美国","University news","site:mit.edu OR site:harvard.edu OR site:princeton.edu research university"),
("美国","University leadership","university president OR provost OR chancellor appointed OR resigns OR named"),
("美国","Federal education","White House OR Secretary of Education OR Department of Education higher education executive order OR report OR policy"),
("美国","Major awards","Nobel Prize OR Fields Medal OR Turing Award OR National Medal of Science"),
("美国","Academies","National Academy of Sciences OR National Academy of Engineering OR Highly Cited Researchers elected OR award"),
("美国","East coast leadership","Harvard OR Yale OR Princeton OR Columbia OR Cornell OR Rutgers OR Ohio State OR Dartmouth OR Brown OR MIT president OR provost appointed OR resigns"),
("美国","Major science","university research world first OR landmark discovery OR major breakthrough")]
us_schools=[["Massachusetts Institute of Technology","MIT"],["Princeton University","Princeton"],["Harvard University","Harvard"],["Yale University","Yale"],["Stanford University","Stanford"],["California Institute of Technology","Caltech"],["University of Pennsylvania","UPenn","Penn"],["Duke University","Duke"],["University of Chicago","UChicago"],["Northwestern University","Northwestern"],["Johns Hopkins University","Johns Hopkins"],["Columbia University","Columbia"],["Dartmouth College","Dartmouth"],["Cornell University","Cornell"],["Carnegie Mellon University","Carnegie Mellon","CMU"],["Rice University"],["Vanderbilt University","Vanderbilt"],["Brown University"],["Washington University in St. Louis","WashU"],["University of Notre Dame","Notre Dame"],["University of California Berkeley","UC Berkeley"],["University of California Los Angeles","UCLA"],["Georgetown University","Georgetown"],["Emory University","Emory"],["University of Michigan Ann Arbor","University of Michigan","UMich"],["University of Virginia","UVA"],["University of Southern California","USC"],["University of North Carolina at Chapel Hill","UNC Chapel Hill"],["Georgia Institute of Technology","Georgia Tech"],["University of California San Diego","UC San Diego","UCSD"],["Tufts University","Tufts"],["New York University","NYU"],["Boston College"],["Wake Forest University","Wake Forest"],["Boston University"],["University of Florida"],["University of California Irvine","UC Irvine"],["University of California Davis","UC Davis"],["University of Wisconsin Madison","UW Madison","UW-Madison"],["University of Illinois Urbana Champaign","UIUC","Illinois Urbana-Champaign"],["University of Texas at Austin","UT Austin"],["Northeastern University","Northeastern"],["Villanova University","Villanova"],["Case Western Reserve University","Case Western Reserve"],["University of California Santa Barbara","UC Santa Barbara","UCSB"],["Lehigh University","Lehigh"],["Ohio State University Columbus","Ohio State University","Ohio State"],["Rutgers University - New Brunswick","Rutgers New Brunswick","Rutgers"],["University of Rochester"],["University of Washington"],["University of Maryland College Park","University of Maryland"],["College of William & Mary","William & Mary","William and Mary"],["University of Georgia"],["Virginia Tech"],["University of Miami"],["Pennsylvania State University University Park","Penn State","Pennsylvania State University"],["Purdue University West Lafayette","Purdue University","Purdue"],["Santa Clara University"],["Brandeis University","Brandeis"],["Tulane University","Tulane"],["George Washington University"],["University of Pittsburgh","Pitt"],["Texas A&M University","Texas A&M"],["Stevens Institute of Technology","Stevens Institute"],["University of Minnesota Twin Cities","University of Minnesota"],["University of Massachusetts Amherst","UMass Amherst"],["Florida State University"],["Stony Brook University SUNY","Stony Brook University","Stony Brook"],["Rensselaer Polytechnic Institute","RPI"],["Michigan State University","Michigan State"],["University of California Merced","UC Merced"],["Syracuse University","Syracuse"],["University of Connecticut","UConn"],["Worcester Polytechnic Institute","WPI"],["North Carolina State University Raleigh","North Carolina State University","NC State"],["Binghamton University SUNY","Binghamton University"],["Indiana University Bloomington","Indiana University"],["Howard University"],["Rutgers University - Newark","Rutgers Newark"],["Pepperdine University","Pepperdine"],["Clemson University","Clemson"],["Colorado School of Mines"],["Drexel University","Drexel"],["University of California--Riverside","UC Riverside"],["Southern Methodist University","SMU"],["Fordham University","Fordham"],["University of Delaware"],["University at Buffalo SUNY","University at Buffalo","SUNY Buffalo"],["New Jersey Institute of Technology","NJIT"],["Baylor University","Baylor"],["Texas Christian University","TCU"],["Marquette University","Marquette"],["Yeshiva University","Yeshiva"],["Gonzaga University","Gonzaga"],["American University"],["Rochester Institute of Technology","RIT"],["University of Missouri","Mizzou"],["University of Illinois Chicago","UIC"],["Rutgers University - Camden","Rutgers Camden"],["University of Iowa"],["University of San Diego"],["Saint Louis University"],["Chapman University","Chapman"],["Auburn University","Auburn"],["Elon University","Elon"],["University of South Florida","USF"],["Creighton University","Creighton"],["Florida International University","FIU"],["University of California Santa Cruz","UC Santa Cruz"],["University of Colorado Boulder","CU Boulder"],["Temple University","Temple"]]
def school_match(t):
    return any(re.search(r"(?<!\\w)"+re.escape(a)+r"(?!\\w)",t,re.I) for school in us_schools for a in school)
for school in us_schools:
    sources.append(("美国",school[0],'"'+school[0]+'" (president OR provost OR chancellor OR "board chair" OR "board of trustees") (appointed OR named OR elected OR resigns OR retires)'))
elite=r"北京大学|清华大学|中国人民大学|北京航空航天大学|北京理工大学|中国农业大学|北京师范大学|中央民族大学|南开大学|天津大学|大连理工大学|东北大学|吉林大学|哈尔滨工业大学|复旦大学|同济大学|上海交通大学|华东师范大学|南京大学|东南大学|浙江大学|中国科学技术大学|厦门大学|山东大学|中国海洋大学|武汉大学|华中科技大学|湖南大学|中南大学|中山大学|华南理工大学|四川大学|重庆大学|电子科技大学|西安交通大学|西北工业大学|西北农林科技大学|兰州大学|国防科技大学|国防科学技术大学"
def us_editorial(n):
    t=n["title"]
    if re.search(r"\bintern(ship|s)?\b|summer research program|job opening|job posting|apply now|career fair|student spotlight|campus event|webinar|workshop|football|basketball|game recap|scholarship application|admissions deadline|obituary",t,re.I): return -1
    if re.search(r"Nobel Prize|Fields Medal|Turing Award|Lasker Award|Wolf Prize|Breakthrough Prize|National Medal of Science|National Medal of Technology",t,re.I) and re.search(r"win|award|receive|honor|announce|laureate|recipient",t,re.I): return 100
    if re.search(r"White House|Trump|U\.S\. President|US President|Department of Education|Education Secretary|Secretary of Education|Deputy Secretary of Education|Congress|Supreme Court",t,re.I) and re.search(r"higher education|universit|college|student aid|student loan|education funding|research funding|education policy|education department",t,re.I) and re.search(r"executive order|major|national|federal|signs|announc|rule|legislation|budget|report|speech|ruling|abolish|overhaul|reform|bill|ban|cut|funding",t,re.I): return 98
    if re.search(r"president|vice president|provost|chancellor|vice chancellor|board chair|chair of the board|chair of trustees|trustees chair|regents chair",t,re.I) and re.search(r"appoint|elect|names? |named|select|resign|retir|step[s]? down|departure|inaugurat|interim|succeed|oust",t,re.I) and school_match(t): return 90
    if re.search(r"National Academy of Sciences|National Academy of Engineering|National Academy of Medicine|Highly Cited Researcher|Clarivate",t,re.I) and re.search(r"elect|appoint|award|honor|named|induct|breakthrough|list|announce",t,re.I): return 90
    if re.search(r"world.first|first.ever|first in the world|landmark discovery|major breakthrough|historic breakthrough|unprecedented discovery|national research initiative",t,re.I) and re.search(r"research|scientist|universit|discover|science|technology|medical|physics|quantum|fusion|genome|education",t,re.I): return 88
    if re.search(r"national report|nationwide study|national survey|national assessment|landmark report",t,re.I) and re.search(r"higher education|universit|college|postsecondary|research funding",t,re.I): return 85
    return -1

def editorial(n):
    if n["region"]!="中国": return us_editorial(n)
    t=n["title"]
    if re.search(r"候选人|曾.*入围|校友风采|招聘|招生简章|讲座|交流平台|供需对接|签约仪式|校园活动",t): return -1
    if re.search(r"诺贝尔奖|菲尔兹奖|图灵奖|国家最高科学技术奖|国家自然科学奖|国家技术发明奖|国家科学技术进步奖",t) and re.search(r"获|颁|揭晓|公布|授予",t): return 100
    if re.search(r"院士|长江学者|杰青|国家杰出青年科学基金|千人计划",t) and re.search(r"当选|增选|任命|履新|卸任|获奖|入选|名单|公布|逝世|突破|发现|担任|出任",t): return 95
    if re.search(elite,t) and re.search(r"党委书记|校长|党委副书记|副校长",t) and re.search(r"任命|履新|卸任|出任|任职|调整|任免|不再担任|新任|担任",t): return 90
    if re.search(r"全球首次|世界首次|国际首次|人类首次|世界首个|全球首个|国家重大科技|国家重大科学|国际重大科学",t) and re.search(r"发现|突破|研制|实现|发布|建成|成果",t): return 90
    if re.search(r"国务院|教育部|中共中央|中央办公厅",t) and re.search(r"高等教育|高校|大学|学位|研究生",t) and re.search(r"印发|发布|出台|决定|意见|方案|条例|改革",t): return 85
    return -1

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
        title=re.sub(r"\s+(?:\||[-–—])\s+"+re.escape(publisher)+r"\s*$","",title,flags=re.I)
        title=re.sub(r"\s+\|\s+(?:Newswise|EurekAlert!?|Phys\.org|ScienceDaily)\s*$","",title,flags=re.I)
        desc=html.unescape(re.sub(r"<[^>]+>"," ",item.findtext("description") or ""))
        desc=re.sub(r"\s+"," ",desc).strip()
        summary=desc[:240] if len(desc)>80 and title.lower() not in desc.lower() and publisher.lower() not in desc.lower() else ""
        if not title or re.search(r"football|basketball|game recap|体育赛事|校园活动",title,re.I): continue
        personnel=bool(re.search(r"appoint|named president|provost|chancellor|任命|履新|校长|院长",title,re.I))
        policy=bool(re.search(r"policy|regulation|legislation|federal funding|政策|教育部|规定|条例",title,re.I))
        score=3*personnel+3*policy+2*bool(re.search(r"research|funding|award|科研|院士|重大|突破",title,re.I))
        out.append(dict(title=title,source=publisher,url=item.findtext("link"),published=pub.strftime("%Y-%m-%d %H:%M"),region=region,category="人事变动" if personnel else "教育政策" if policy else "教育要闻",summary=summary,score=score))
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
def norm(t):
    t=re.sub(r"\s+\|\s+(?:Newswise|EurekAlert!?|Phys\.org|ScienceDaily)\s*$","",t,flags=re.I)
    return re.sub(r"[^\w]","",t.lower())
def primary(n):
    return 2 if re.search(r"university|college|institute of technology|\.edu\b|大学|学院|教育部|White House",n["source"],re.I) else 0 if re.search(r"Newswise|EurekAlert|Phys\.org",n["source"],re.I) else 1
unique={}
for n in rows: n["score"]=editorial(n)
for n in sorted((n for n in rows if n["score"]>=0),key=lambda n:(n["score"],n["published"]),reverse=True):
    key=norm(n["title"])
    match=next((k for k in unique if k==key or (len(key)>35 and len(k)>35 and difflib.SequenceMatcher(None,k,key).ratio()>=0.94)),None)
    if match is None: unique[key]=n
    elif primary(n)>primary(unique[match]): unique[match]=n
p.write_text(json.dumps({"updated":now.strftime("%Y-%m-%d %H:%M ET"),"articles":list(unique.values())[:100]},ensure_ascii=False,indent=2))
