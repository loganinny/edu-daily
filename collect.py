import concurrent.futures, datetime as dt, json, os
from pathlib import Path
from zoneinfo import ZoneInfo
from scripts.fetch import collect
from scripts.relevance import editorial, us_schools
from scripts.deduplicate import merge
now=dt.datetime.now(ZoneInfo("America/New_York"))
today=now.date()
sources=json.loads(Path("config/sources.json").read_text())
for school in us_schools:
    sources.append(("美国",school[0],'"'+school[0]+'" (president OR provost OR chancellor OR "board chair") (appointed OR named OR elected OR resigns OR retires)'))
for school in json.loads(Path("config/universities_cn.json").read_text()):
    sources.append(("中国",school,'"'+school+'" (校长 OR 党委书记 OR 院士 OR 杰青 OR 长江学者) (任命 OR 履新 OR 当选 OR 获奖 OR 突破)'))
region=os.environ.get("COLLECT_REGION","all")
if region!="all": sources=[s for s in sources if s[0]==region]
rows=[];success=0
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    futures=[pool.submit(collect,s) for s in sources]
    for f in concurrent.futures.as_completed(futures):
        try: rows.extend(f.result());success+=1
        except Exception as e: print("Feed error:",e)
if not success: raise SystemExit("All feeds failed; preserving existing edition")
p=Path("news.json")
for n in rows: n["score"]=editorial(n)
old=json.loads(p.read_text()) if p.exists() else {}
retained=[n for n in old.get("articles",[]) if region!="all" and n["region"]!=region and n["published"].startswith(str(today))]
selected=merge([n for n in rows if n["score"]>=0]+retained)[:100]
p.write_text(json.dumps({"updated":now.strftime("%Y-%m-%d %H:%M ET"),"articles":selected},ensure_ascii=False,indent=2))
print("Successful feeds:",success,"/",len(sources),"Selected:",len(selected))
