import re
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
us_schools=json.loads((ROOT/'config/universities_us.json').read_text())
elite='|'.join(json.loads((ROOT/'config/universities_cn.json').read_text()))
def school_match(t):
    return any(re.search(r"(?<!\\w)"+re.escape(a)+r"(?!\\w)",t,re.I) for school in us_schools for a in school)
def us_editorial(n):
    t=n["title"]
    if re.search(r"\bobituary\b|\bin memoriam\b|\bpaid content\b|\bsponsored\b|广告|讣告|追悼会|商业推广",t,re.I): return -1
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

