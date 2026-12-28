import re,json
from pathlib import Path
from scripts.campuses import host_school, SCHOOLS
from scripts.research import SCIENCE_HOSTS, supported_participants
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
us_schools=json.loads((ROOT/'config/universities_us.json').read_text())
cn_schools=json.loads((ROOT/'config/universities_cn.json').read_text())
scholars=json.loads((ROOT/'config/scholars.json').read_text()).get('scholars',[])
extra_east=[["Seton Hall University","Seton Hall"],["University of Scranton"],["Siena University"],["Fordham University"],["St. John's University"],["Drexel University"],["Rowan University"],["Montclair State University"],["The College of New Jersey"],["Stockton University"],["Buffalo State University"],["University of Massachusetts Boston","UMass Boston"],["University of New Hampshire","UNH"],["University of Maine"],["University of Vermont","UVM"],["University of Rhode Island","URI"],["Ohio University"],["University of Cincinnati"],["University of Toledo"],["Kent State University"],["Miami University"],["Cleveland State University"],["Bowling Green State University"],["Wright State University"],["Youngstown State University"],["Dartmouth College"],["Amherst College"],["Williams College"],["Swarthmore College"],["Wellesley College"],["Wesleyan University"],["Middlebury College"],["Bowdoin College"],["Bates College"],["Colby College"],["Haverford College"],["Bryn Mawr College"],["Vassar College"],["Hamilton College"],["Colgate University"],["Barnard College"]]
AMBIGUOUS={"Penn","Duke","Columbia","Temple","Chapman","Rutgers"}
def school_match(t,include_extra=True):
    if re.search(r"\bIU Bloomington\b",t,re.I): return True
    for school in us_schools+(extra_east if include_extra else []):
        for a in school:
            if a in AMBIGUOUS and a!="Rutgers":
                # Bare surnames and city names are not institutional evidence.
                continue
            if re.search(r"(?<!\w)"+re.escape(a)+r"(?!\w)",t,0 if len(a)<=4 else re.I): return True
    return False
def host(n):
    return (urlsplit(n.get("source_url") or n.get("url") or "").hostname or "").lower()
STATE_AND_EDUCATION_NEWS = frozenset({'the74million.org', 'commonwealthbeacon.org', 'vtdigger.org', 'newjerseymonitor.com', 'universitybusiness.com', 'mainemorningstar.com', 'nysfocus.com', 'rhodeislandcurrent.com', 'ohiocapitaljournal.com', 'penncapital-star.com', 'newhampshirebulletin.com', 'ctmirror.org'})

def trusted(n):
    h=host(n);s=n.get("source","")
    return bool(h.removeprefix("www.") in STATE_AND_EDUCATION_NEWS or re.search(r"\.(edu|gov)(\.cn)?$",h) or any(h==x or h.endswith("."+x) for x in ("cas.cn","science.org","nature.com","reuters.com","apnews.com","nytimes.com","wsj.com","washingtonpost.com","insidehighered.com","chronicle.com","highereddive.com","news.cn","xinhuanet.com","people.com.cn","gmw.cn","eol.cn","stdaily.com","sciencenet.cn","ed.gov","nsf.gov","cae.cn","infzm.com","thepaper.cn","bjnews.com.cn","ce.cn","politico.com","thehill.com","bostonglobe.com","nafsa.org","iie.org","aau.edu","uncf.org","nasonline.org","nam.edu","nae.edu","acenet.edu","edsource.org","inquirer.com","npr.org","thegrio.com","timeshighereducation.com","theguardian.com","hechingerreport.org","edweek.org","chinanews.com.cn","jyb.cn","educationnext.org","chalkbeat.org","thecrimson.com","thedp.com","cornellsun.com")) or re.search(r"Reuters|Associated Press|Washington Post|New York Times|Wall Street Journal|Inside Higher Ed|Chronicle of Higher Education|新华社|人民日报|中国科学院|教育部|科技日报|光明日报|教育在线|加州理工",s,re.I))
def result(score,category,reason):return score,category,reason
# Topic exclusions run before scoring, even for manually verified or retained items.
SPORTS_TITLE=r"\b(?:sports?|athletics?|athletes?|NCAA|NIL|football|basketball|baseball|softball|soccer|hockey|volleyball|tennis|lacrosse|wrestling|swimming|playoffs?|bowl game|game recap|coaches?|coaching|recruiting class|touchdown|scoreboard|quarterback|championship|CFP)\b"
def hard_exclusion(n):
    t=n.get("title","");s=n.get("source","");u=n.get("url","")
    # Search indexes return job advertisements, databases and evergreen landing pages
    # even when a source is reputable; these are not news.
    if re.search(r"\b(?:job with|job listing|job opening|job posting|faculty position|open[- ]rank|tenure[- ]track|adjunct faculty|apply now|career opportunities|assistant director of|director of interprofessional|employment opportunities|EJ\d{6,}|ERIC number)\b",t,re.I) or re.search(r"jobs\.|careers\.|eric\.ed\.gov",host(n),re.I) or re.search(r"/(?:jobs?|careers|employment|vacancies)/",urlsplit(u).path,re.I):
        return "招聘或文献数据库"
    if re.fullmatch(r"\s*(?:International Students?|Admissions?|Faculty|Research|Research Results|Study Abroad|Student Services|International Education|研究成果|科研成果|院士增选|院士名单|[^，。！？]{2,30}国际合作(?:与)?交流处)[\s.!。]*",t,re.I):
        return "栏目或静态页面"
    if n.get("region") == "美国":
        source_host = host(n)
        if source_host.startswith(("pure.", "scholars.", "profiles.")) and not re.search(
                r"appoint|award|elected|named|announc", t, re.I):
            return "高校人员或科研项目目录"
        if re.search(r"\b(?:career advising|early career faculty development fund|faculty activity reporting|"
                     r"research funding opportunities|career services|funding opportunities|employment listings)\b",t,re.I):
            return "求职、资金申报或校内事务页面"
        if re.search(r"(?:^|\.)(?:slashtest|ezproxy|guides|libguides|researchguides|careers|jobs|muse)\.", source_host) or re.search(
                r"Library Research Guides|Project MUSE", s, re.I):
            return "图书馆指南、目录或职位页面"
        if re.search(r"\b(?:research funding database training|database training|travel fund for|"
                     r"reception and awards ceremony|software engineer [–-]|Mintel Reports|"
                     r"hosts? .*conference|team up at .*summit|faculty and alumni discuss)\b", t, re.I):
            return "例行活动、个人机会或数据库"
        if re.search(r"^[A-Za-z.' -]{3,45}\s*\|\s*[^|]+\s*\|", t) and not re.search(r"appoint|elected|award", t, re.I):
            return "个人目录页面"
    if n.get("region") == "美国" and re.search(
            r"dissertation (?:proposal|defen[cs]e)|thesis (?:proposal|defen[cs]e)|support space|"
            r"office hours|information session|open house|taxation of international students|"
            r"holiday hours|holiday closure|student spotlight|meet (?:our|the) students?",
            t, re.I):
        return "学生个人活动或例行服务通知"
    if n.get("region") == "中国" and re.search(r"评测基准与数据集|研究成果\s*\|\s*(?:FinLab|首页)",t,re.I):
        return "科研栏目或数据目录"
    if n.get("region") == "中国" and re.search(r"直播预告|招生宣讲|宣讲会|招生说明会|奖学金.*座谈会", t):
        return "例行招生活动或校内座谈"
    if n.get("region")=="美国" and (re.search(SPORTS_TITLE,t,re.I) or re.search(r"\bThe Athletic\b|\bESPN\b|Sports Illustrated",s,re.I) or re.search(r"/(?:sports|athletics)/",urlsplit(u).path,re.I)):
        return "体育赛事、体育产业或体育治理，不属于核心高教选题"
    if n.get("region")=="中国":
        if re.search(r"考点工作|考试现场|初试顺利结束|全力保障.*考试|考生参加.*招生考试|口语强化培训班|留学生工作会议|开班式|考试服务|考试保障",t):return "例行校园考务或培训"
        if re.search(r"体育赛事|体育竞技|篮球|足球|田径赛|运动会|体育联赛|体育比赛",t):return "体育活动"
        if re.search(r"中国知网|CNKI|全球前2%|全球前百分之二",t,re.I) and re.search(r"高被引|科学家|学者",t):return "非科睿唯安高被引榜单"
        if re.search(r"传达学习|专题学习|集体学习|学习贯彻|学习研讨|师生热议|热烈反响",t) and re.search(r"党委|党支部|党总支|师生|学院|高校|大学|学生工作部",t):return "校内学习或传达活动"
    return ""
def classify(n):
    t=n["title"];s=n.get("source","");summary=n.get("summary","");alltext=" ".join([t,s,summary]);h=host(n);is_trusted=trusted(n)
    exclusion=hard_exclusion(n)
    if exclusion:return result(-1,"",exclusion)
    if not t or len(t)>300 or re.search(r"facebook|instagram|linkedin|twitter|tiktok|youtube|reddit|pinterest",h+" "+s,re.I):return result(-1,"","社交媒体或异常标题")
    if re.search(r"\bintern(ship|s)?\b|summer research program|job opening|job posting|apply now|career fair|student spotlight|campus event|webinar|workshop|football|basketball|game recap|scholarship application|admissions deadline|sponsored|paid content|招聘|招生简章|讲座|交流平台|供需对接|签约仪式|校园活动|校友风采|学生风采|校名石揭幕|揭牌仪式|校内专题学习|校党委常委会.*学习|校党委.*传达学习|学校党委常委会.*学习|学校党的建设工作领导小组.*学习|热烈反响|师生热议",t,re.I):return result(-1,"","一般校园、招聘或宣传")
    if n["region"]=="中国":
        if re.search(r"高被引(?:学者|科学家).*?(?:TOP\s*\d+\s*%|前\s*\d+\s*%|百分之)",t,re.I) and not re.search(r"科睿唯安|Clarivate",alltext,re.I):return result(-1,"","非科睿唯安高被引名单的宽泛百分位荣誉")
        if re.search(r"诺贝尔奖|菲尔兹奖|图灵奖|国家最高科学技术奖|国家自然科学奖|国家技术发明奖|国家科学技术进步奖",t) and re.search(r"获|颁|揭晓|公布|授予|入选",t):return result(100,"科研与学术","国家或国际最高奖项")
        if re.search(r"院士|长江学者|杰青|国家杰出青年科学基金|千人计划|高被引科学家|高被引学者",t) and re.search(r"当选|增选|任命|履新|卸任|获奖|入选|名单|公布|逝世|突破|发现|担任|出任|辞任",t) and not re.search(r"候选人|曾.*入围",t):
            if re.search(r"院士",t) and not re.search(r"中国科学院|中国工程院|国家科学院|国家工程院|英国皇家学会|欧洲科学院|院士逝世|院士.*逝世|逝世|院士名单|新增院士",alltext) and not is_trusted:return result(-1,"","院士层级或信源不明")
            return result(94,"人事变动","国家级人才重要动向")
        if any(school in alltext for school in cn_schools) and re.search(r"党委书记|校长|党委副书记|副校长",t) and re.search(r"任命|履新|卸任|出任|任职|调整|任免|不再担任|新任|担任|辞任|接任|换届",t):return result(92,"人事变动","985高校校级人事")
        if re.search(r"习近平|中共中央|国务院|教育部|中央办公厅|全国人大|全国高校|十三部门|多部门|五部门",alltext) and re.search(r"高等教育|高校|大学|学位|研究生|科研|基础研究",alltext) and re.search(r"印发|发布|出台|决定|意见|方案|条例|改革|指示|重要讲话|重要会议|部署|规划|重大政策|报告|新规",t) and is_trusted:
            if re.search(r"考研.*提醒|招生考试.*准备就绪|考生.*诚信|考试.*举报|师生热议|学习贯彻",t):return result(-1,"","例行考试通知或校内学习活动")
            return result(93,"教育政策","国家级高教或科研政策")
        if is_trusted and re.search(r"大学|高校|学院|研究所|研究院|科学院|研究团队|科研团队|《科学》|《物理世界》|Nature|Science|Cell|核光钟|胶球",alltext,re.I) and re.search(r"全球首次|世界首次|国际首次|人类首次|世界首个|全球首个|国家重大科技|国家重大科学|国际重大科学|十大.*突破|年度.*突破|全球.*进展|首次.*实现|首次.*发现|重大.*突破|突破性|重大.*成果",t) and re.search(r"发现|突破|研制|实现|发布|建成|成果|入选|研究|科学",alltext):return result(89,"科研与学术","国家级或世界级科研进展")
        if is_trusted and re.search(r"高等教育|高校|大学",t) and re.search(r"全国性|全国.*报告|重大改革|高等教育.*十大事件|高等教育.*发展报告|雄安校区|高校疏解",t):return result(82,"教育要闻","全国性高等教育重大进展")
        if is_trusted and any(school in alltext for school in cn_schools):
            if re.search(r"全国重点实验室|国家重点实验室|国家重大科研平台|重大科学装置|国家实验室",t) and re.search(r"获批|揭晓|启用|建成|成立|获准|验收|启动",t):return result(84,"科研与学术","985高校国家级科研平台")
            if re.search(r"学科调整|学科重组|办学体制改革|招生制度改革|校区启用|大学合并|重组|重大国际合作",t) and re.search(r"启动|实施|发布|获批|成立|正式|公布|决定|改革",t):return result(83,"教育要闻","985高校重大机构或制度改革")
        if is_trusted and re.search(r"高校|高等教育|大学|研究生|留学生|学位",t) and re.search(r"全国.*(?:统计|数据|调查|报告)|教育部.*(?:发布|公布|调整)|学位.*(?:新规|改革)|研究生.*(?:培养改革|制度改革)",t):return result(85,"教育政策","高教制度或全国统计")
        # Secondary tier: concrete sector developments, not generic campus promotion.
        if is_trusted and re.search(r"高等教育|高校|大学|研究生|博士生|留学生|学位",alltext) and re.search(r"招生计划|博士招生|研究生招生|学位授权|学科专业|师资队伍|学费调整|教育经费|科研经费|国际学生|国际合作|联合培养|合作办学|人才培养改革|人才引进|就业报告|新增专业|撤销专业|课程改革|办学许可|办学资格",t) and re.search(r"发布|公布|调整|改革|获批|启动|新增|撤销|签署|建立|实施|扩大|减少|报告|数据|计划|政策|提升|推动|合作|招生|成立",t):
            return result(76,"教育要闻","高教制度、人才培养或国际合作新进展")
        if is_trusted and any(school in alltext for school in cn_schools) and re.search(r"Nature|Science|Cell|柳叶刀|顶刊|研究成果|科研成果|院士增选|院士名单|科研团队|研究团队",alltext,re.I) and re.search(r"发表|发现|揭示|研发|研制|突破|成果|提出|实现",t):
            return result(77,"科研与学术","重点高校实质性科研成果")
        if is_trusted:
            if re.search(r"大学|高校|学院|研究生",alltext) and re.search(
                    r"双学位|国家(?:级|卓越|战略).{0,12}(?:人才培养基地|培养计划|人才培养项目)|中外联合培养|联合学位",t) and re.search(
                    r"共建|新增|设立|联合推出|合作发布|签署|成立|获批|启动|落地|开设|批准",t):
                return result(85,"教育要闻","高校学位合作或国家级人才培养项目")
            if re.search(r"中国留学生|来华留学生|中国学生出国留学|中国留学人员",t) and re.search(
                    r"占比|人数|规模|增长|下降|统计|同比|报告|数据",t):
                return result(80,"教育要闻","跨境高等教育与留学规模变化")
            if re.search(r"青年科学家奖|科学技术奖|科学大奖|杰出科学家奖",t) and re.search(
                    r"获得|颁发|获奖|授予|荣获|揭晓",t) and re.search(
                    r"大学|高校|中国科学院|中国工程院|研究所|教授",summary):
                return result(79,"科研与学术","高校或科研院所团队获科研奖项")
            if re.search(r"大学|高校", t) and re.search(r"新设|成立|组建|撤销|增设",t) and re.search(
                    r"学院|学部|交叉学科|研究院", t) and not re.search(r"周年|纪念|社团|校友会|基金会", t):
                return result(78, "教育要闻", "高校院系与学科布局调整")
            if re.search(r"(高校|大学|科研院所|高校院所)",alltext) and re.search(
                    r"技术转移转化中心|科技成果转化|成果转化中心|解码成果转化|高校技术转移",t) and re.search(
                    r"共建|启用|改革|试点|报告|突破|发布|揭牌|建设|获批|投入运行|成立",alltext):
                return result(80, "教育要闻", "高校科研成果转化制度与平台建设")
            if re.search(r"(?:中国教育学|高等教育|研究生教育|教育研究).*(?:十大学术热点|十大热点|十大进展|年度报告|蓝皮书)",t):
                return result(79, "教育要闻", "高等教育与教育研究年度趋势")
            if re.search(r"学位\s*[+＋]|高层次人才培养专项|学位授予点|学位授权点|研究生教育改革|博士生培养",t) and re.search(
                    r"试行|管理办法|解读|政策|协同育人|联合培养|改革|评估|撤销|新增|调整|质量保障",alltext):
                return result(88,"教育政策","学位制度及研究生培养改革")
            if re.search(r"教材|评价激励|课程体系",t) and re.search(r"教材",alltext) and re.search(
                    r"教育部|全国|国家级|中国原创性教材",alltext) and re.search(r"试点|改革|制度建设",alltext):
                return result(82,"教育政策","国家教材建设与评价改革")
            if re.search(r"全国杰出专业技术人才|国家卓越工程师|国家教学名师|国家级教学成果奖|国家杰出工程师",t) and re.search(
                    r"获评|获得|荣获|表彰|授予|入选|揭晓",t) and re.search(r"教授|大学|高校|研究院|研究所",alltext):
                return result(85,"人事变动","高校人才获国家级表彰")
            if re.search(r"大学|高校|学院",alltext) and re.search(r"捐[资赠款]?\s*[\d.]+[万亿]|捐赠|捐资",t) and re.search(
                    r"(?:\d{3,}(?:\.\d+)?万|[1-9]\d*(?:\.\d+)?亿|[一二三四五六七八九十]千万|亿元)",alltext) and re.search(
                    r"基金|科研|人才培养|助学|奖学|学科建设",alltext):
                return result(80,"教育要闻","高校获重要教育或科研捐赠")
            if re.search(r"多所高校|多所大学|高校学生|高校资助|大学生",t) and re.search(r"资助|助学贷款|奖助学金|助学金",t) and re.search(
                    r"多所|全国|标准|新规|实施|提高|新政|机制|扩大",t):
                return result(76,"教育要闻","高校经费与学生资助制度")
            if re.search(r"(?:高校|大学|研究生|本科|学科|留学)",alltext) and re.search(
                    r"跨省招生|扩大招生|扩招|缩招|专业调整|新设专业|停招|本科专业|学科布局|联合学位|中外合作办学|留学基金委|国际合作培养|联合研究中心|联合实验室|来华留学",t) and re.search(
                    r"新增|扩大|调整|获批|入选|实施|改革|发布|立项|启动|签署|停招|扩招|成立|建立|设立|取消|减少",t):
                return result(79,"教育要闻","高校招生、学科调整或跨境教育合作")
            if re.search(r"大学|高校|研究院|研究所|中国科学院",alltext) and re.search(
                    r"科研团队|教授团队|课题组|研究团队|团队在|院士团队|研究人员",alltext) and re.search(
                    r"揭示|发现|提出|阐明|构建|研制|新进展|实现|取得.*进展|首次|研发|解析|新机制|新方法",t) and re.search(
                    r"发表|刊发|期刊|论文|登上|成果|Nature|Science|Cell|自然[·》]|科学[》]|国家重点实验室",alltext,re.I):
                return result(77,"科研与学术","高校和科研院所正式公布的研究进展")
        return result(-1,"","与核心选题不符")
    school = host_school(n.get("source_url")) or host_school(n.get("url"))
    if h.removeprefix("www.") in SCIENCE_HOSTS:
        if n.get("date_evidence") in {"publisher_page", "publisher_feed"} and supported_participants(n):
            return result(76, "科研与学术", "原文确认美国重点高校参与研究")
        return result(-1, "", "未核实美国高校参与的研究")
    if school:
        alltext += " " + school
    if re.search(r"\b(?:European|UK|British|Canadian|Australian|New Zealand|Irish|German|French|India|Indian) (?:research funding|universit(?:y|ies)|higher education|colleges|student visas?)\b",t,re.I) and not re.search(r"\b(?:US|U\.S\.|United States|American)\b",t):
        return result(-1,"","非美国高等教育动态")
    if re.search(r"obituary|in memoriam|class president|student government|police department|law enforcement|chief development officer|real estate|construction firm|president emeritus|president of (?:the )?.*(?:society|association|club|company|foundation)|presidential search committee|commencement (?:speaker|address)",t,re.I):return result(-1,"","非校级人事或例行消息")
    if re.search(r"Nobel Prize|Fields Medal|Turing Award|Lasker Award|Wolf Prize|Breakthrough Prize|National Medal of Science|National Medal of Technology",t,re.I) and re.search(r"win|award|receiv|honor|announc|laureate|recipient",t,re.I):return result(100,"科研与学术","国际重大奖项")
    gov=re.search(r"White House|Trump|U\.S\. President|US President|Department of Education|Education Secretary|Secretary of Education|Deputy Secretary of Education|Under Secretary of Education|Education Department|Congress|Supreme Court|federal court|appeals court|appeals judge|court of appeals|federal judge|Senate|House of Representatives",alltext,re.I)
    edu=re.search(r"higher ed|universit|college|postsecondary|student aid|student loan|research funding|Pell Grant|GI Bill|law school|accredit|international student|foreign student|foreign nationals|student visa|F-1 visa|academic freedom|HBCU|research grants|faculty",t+" "+summary,re.I)
    if is_trusted and re.search(r"\b(?:donations?|gifts?|endowment|philanthropy)\b",t,re.I) and re.search(
            r"\b(?:academic|medical|university|campus) research (?:centers?|institutes?)|academic centers?|research institutes?",t+" "+summary,re.I) and re.search(
            r"\b(?:fund|funded|gifts?|launched?|creat\w*|million|billion)\b",t+" "+summary,re.I):
        return result(80, "教育要闻", "学术研究中心建设与捐赠经费")
    if is_trusted and edu and re.search(r"\b(?:grant|funding|funds|aid)\b",t,re.I) and re.search(
            r"\b(?:cancel\w*|reinstat\w*|receiv\w*|restor\w*|freeze|rescind\w*)\b",t,re.I) and re.search(
            r"\b(?:HBCUs?|colleges?|universities|university|faculty)\b",t+" "+summary,re.I):
        return result(84,"教育政策","高等教育资助与项目经费变动")
    if is_trusted and gov and edu and re.search(r"executive order|major|national|federal|setback|court|injunction|signs|announc|rule|legislation|budget|report|speech|ruling|abolish|overhaul|reform|bill|ban|cut|funding|appeal|revoke|retain|accredit|passes|opens|strike|blocks|restore|lawsuit|sue",t,re.I):return result(95,"教育政策","联邦高教重大政策、立法或诉讼")
    leadership=r"\b(?:president|vice president|provost|chancellor|vice chancellor|board chair|chair of (?:the )?board|chair of (?:the )?trustees|trustees chair|regents chair|chief academic officer)\b"
    movement=r"appoint|elect|names?\b|named|select|resign|retir|steps? down|stepping down|departure|inaugurat|interim|succeed|oust|contract extension|continue to lead|conclude tenure|leadership transition|to lead"
    if re.search(leadership,t,re.I) and re.search(movement,t,re.I) and (school or school_match(t+" "+s)) and (re.search(r"university|college|provost|chancellor|trustees|regents|academic affairs",t,re.I) or h.endswith(".edu")) and not re.search(r"researcher named president|professor (?:named|elected) president|president of (?:a|an|the) (?!university|college)",t,re.I):return result(92,"人事变动","重点高校校级人事")
    if is_trusted and re.search(r"elected|appointed|named|receives|wins|awarded|laureate|inducted|resigns|retires|breakthrough|highly cited",t,re.I):
        for person in scholars:
            if re.search(r"(?<!\w)"+re.escape(person["name"])+r"(?!\w)",t,re.I) and re.search(r"academy|university|professor|research|scientist|award|prize|fellow|provost|chancellor|highly cited",alltext,re.I):
                return result(91,"人事变动","目录中的院士或高被引学者重要动向")
    if re.search(r"National Academy of Sciences|National Academy of Engineering|National Academy of Medicine|Royal Society|Highly Cited Researcher|Clarivate",t,re.I) and re.search(r"elect|appoint|award|honor|named|induct|breakthrough|list|announce",t,re.I) and is_trusted:return result(91,"人事变动","国家级院士或高被引学者")
    if is_trusted and re.search(r"world.first|first.ever|first in the world|landmark discovery|major breakthrough|historic breakthrough|unprecedented discovery|national research initiative|breakthrough simulation|breakthrough of the year|top science breakthroughs|first (?:quantum|nuclear|successful)|record.breaking|global breakthrough",t,re.I) and re.search(r"research|scientist|universit|discover|science|technology|medical|physics|quantum|fusion|genome|education|caltech|nuclear|mathematics",alltext,re.I):return result(88,"科研与学术","世界级科研突破")
    if is_trusted and re.search(r"NSF in \d{4}|National Science Foundation.*(?:annual report|year in review|research report)|NIH.*(?:annual report|year in review)",t,re.I):return result(88,"科研与学术","国家科研机构年度报告")
    if is_trusted and re.search(r"state (?:says|board|universities)|public colleges|public universities",t,re.I) and re.search(r"must remain neutral|institutional neutrality|governance overhaul|statewide.*(?:ban|reform)|academic freedom .*law",alltext,re.I):return result(82,"教育政策","重要州级高校治理政策")
    if is_trusted and edu and re.search(r"national report|nationwide study|national survey|national assessment|landmark report|major .*report|steep deficits|colleges struggle financially|universities .*financial|higher ed.*(?:cuts|deficits|enrollment|funding)|international student.*(?:declin|drop|record|visa)",t,re.I):return result(84,"教育要闻","全美高教重大趋势")
    if is_trusted and (school or school_match(t+" "+s)) and re.search(r"merger|campus closure|closes (?:its|a) campus|university restructuring|major restructuring|faculty layoffs|eliminat(?:es|ing) .*programs|transformative gift|largest gift|major research center",t,re.I):
        return result(83,"教育要闻","重点高校重大机构或资源变化")
    if is_trusted and edu and re.search(r"international (?:student|enrollment)|student visas?|study abroad|exchange programs",t,re.I) and re.search(r"national|nationwide|federal|visa policy|record|survey|report|sharp decline|new rules|halt|suspend",t,re.I):
        return result(84,"教育要闻","国际教育交流重要政策或趋势")
    if is_trusted and re.search(r"higher education|universit|college|HBCU|research funding|NIH|NSF|student aid|academic freedom|student visa",t,re.I) and re.search(r"appropriation|funding increase|funding freeze|grant cancellation|research grants?|research funding cuts|budget deficit|tuition freeze|enrollment decline|new accreditation standards|financial aid reform|faculty hiring freeze|institutional merger|federal grant|doctoral programs?|graduate loan limits",t,re.I):
        return result(82,"教育要闻","高等教育制度、经费或人才培养重要变化")
    if is_trusted and (school or school_match(t+" "+s)) and re.search(r"research|scientists|researchers|team|physicists",t,re.I) and re.search(r"Nature|Science|Cell|NEJM|The Lancet|\$[0-9]+\s*(?:million|billion)|national research center|national research initiative",t+" "+summary,re.I) and re.search(r"discover|publish|launch|award|receive|establish|develop|demonstrate|find",t,re.I):
        return result(82,"科研与学术","重点高校重要科研论文、项目或平台")
    # Secondary editorial tier for concrete higher-ed developments.
    # Require trusted source plus sector and event evidence, never a quota-only admission.
    if is_trusted and edu and re.search(r"\b(?:enrollment|admissions|tuition|student debt|student loans?|financial aid|accreditation|faculty|tenure|academic freedom|research funding|research grants?|international students?|student visas?|graduate education|doctoral education|higher education|college access|campus safety)\b",t,re.I) and re.search(r"\b(?:change[sd]?|launch(?:es|ed)?|expand(?:s|ed)?|cut[s]?|raise[sd]?|drop[s]?|declin\w*|rise[sn]?|increase[sd]?|decrease[sd]?|fund\w*|reform\w*|report\w*|survey\w*|study|data|rule\w*|regulat\w*|policy|law|bill|court|ruling|lawsuit|ban\w*|halt\w*|restor\w*|budget|decision|vote|approv\w*|announc\w*|strike|union|layoff\w*|freeze|close[sd]?|open[sd]?|merg\w*|restrict\w*|overhaul|challenge\w*)\b",t,re.I):
        return result(76,"教育政策" if gov or re.search(r"\b(?:law|rule|policy|court|legislation|regulation)\b",t,re.I) else "教育要闻","高等教育制度、经费、招生或学术治理新进展")
    if is_trusted and school_match(alltext) and re.search(r"\b(?:university|college|provost|faculty|researchers?|scientists?)\b",alltext,re.I) and re.search(r"\b(?:new (?:research|academic|doctoral|graduate|degree) (?:center|program|institute)|research partnership|international partnership|research grant|million grant|million gift|research institute|academic partnership|research collaboration|new dean|named dean|appoints dean|dean appointed|new provost|new president)\b",t,re.I):
        return result(77,"人事变动" if re.search(r"dean|provost|president",t,re.I) else "教育要闻","重点高校院级人事或实质性教育科研合作")
    if is_trusted and h.endswith(".edu") and school_match(alltext) and re.search(r"\b(?:researchers?|scientists?|study|research|engineers?|physicists?|new discovery)\b",t,re.I) and re.search(r"\b(?:discover\w*|finds?|identified?|develop\w*|reveal\w*|demonstrat\w*|uncover\w*|publish\w*|explain\w*|award\w*|receive\w*|establish\w*|launch\w*|map\w*)\b",t,re.I):
        return result(75,"科研与学术","重点高校实质性科研发现")
    # Independent coverage of campus oversight often names the school only in the headline.
    if is_trusted and (school or school_match(t+" "+s)):
        court_or_inquiry = re.search(
            r"\b(?:sues?|sued|suing|lawsuits?|legal action|settles?|settlements?|indictments?|"
            r"investigat(?:e[ds]?|ing|ions?)|inquir(?:y|ies)|violations?|court orders?)\b", t, re.I)
        governance = re.search(
            r"\b(?:fraternit(?:y|ies)|sororit(?:y|ies)|hazing|title ix|campus safety|"
            r"campus sexual (?:assault|misconduct)|student safety|financial aid|admissions policies|"
            r"academic freedom|research misconduct|civil rights)\b", t+" "+summary, re.I)
        if court_or_inquiry and governance:
            return result(81, "教育要闻", "重点高校校园治理、安全或学生权益相关诉讼与调查")
    if school:
        # A research headline need not repeat the university's name or use a superlative.
        study = re.search(r"\b(stud(?:y|ies)|research(?:ers)?|scientists?|physicists?|engineers?|"
                          r"experiments?|data analysis|peer review|neurons?|neuroscientists?|biologists?|chemists?|new technique)\b", alltext, re.I)
        finding = re.search(r"\b(find(?:s|ings)?|found|show(?:s|ed)?|reveal\w*|report(?:s|ed)?|"
                            r"identify|identified|demonstrat\w*|publish\w*|measur\w*|uncover\w*|"
                            r"discover\w*|explain\w*|develop\w*|detect\w*|evidence|compar\w*|sheds? (?:new )?light on)\b",
                            t + " " + summary, re.I)
        if study and finding:
            return result(78, "科研与学术", "重点高校官网发布的研究成果")
        if re.search(r"\b(?:dean|department head|head of (?:the )?department|director of (?:the )?institute)\b", t, re.I) and re.search(movement, t, re.I):
            return result(80, "人事变动", "重点高校正式公布的院系或研究机构人事任免")
    if is_trusted and (edu or school or re.search(r"\b(?:universities|colleges|higher ed|undergraduates?|campus)\b", alltext, re.I)):
        issue = re.search(
            r"\b(?:tuition|endowments?|financial aid|student (?:loans?|visas?|debt|aid)|admissions?|enrollments?|"
            r"academic freedom|faculty (?:pay|union|hiring)|layoffs?|accreditation|research (?:grants?|funding)|"
            r"international students?|affirmative action|title ix|civil rights|pell grants?|college access|"
            r"degree programs?|campus closures?|campus safety|academic restructuring|tenure|higher education)\b",t,re.I)
        action = re.search(
            r"\b(?:approv\w*|votes?|plans?|merg\w*|suspend\w*|curb\w*|trim\w*|reduc\w*|hikes?|deficits?|"
            r"cuts?|reforms?|limits?|rules?|regulations?|propos\w*|shut\w*|costs?|fees?|fall\w*|surge\w*|"
            r"lawsuits?|investigat\w*|rescind\w*|change\w*|rulings?|report\w*|researchers? (?:found|find)|"
            r"survey|data|restructur\w*|freez\w*|increas\w*|decreas\w*|declin\w*|ris[ei]\w*|settle\w*)\b",t+" "+summary,re.I)
        if issue and action:
            return result(78,"教育政策" if gov or re.search(r"\b(?:rules?|legislation|regulations?)\b",t,re.I)
                          else "教育要闻","高等教育治理、招生、经费及学生权益动态")
    return result(-1,"","与核心选题不符")
def editorial(n):return classify(n)[0]
