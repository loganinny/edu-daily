import concurrent.futures, datetime as dt, hashlib, json, os
from pathlib import Path
from zoneinfo import ZoneInfo
from scripts.fetch import collect
from scripts.relevance import editorial, us_schools
from scripts.deduplicate import merge, canonical, similar

TZ=ZoneInfo("America/New_York")

def source_key(s):
    return hashlib.sha256(json.dumps(s,ensure_ascii=False).encode()).hexdigest()[:24]

def cutoff_for(state, source, mode, today):
    if mode!="incremental": return None
    try:
        value=dt.datetime.fromisoformat(state.get(source_key(source),""))
        return value if value.tzinfo and value.astimezone(TZ).date()==today else None
    except (TypeError,ValueError):
        return None

def combine(old, rows, today):
    retained=[n.copy() for n in old.get("articles",[]) if n.get("published","").startswith(str(today))]
    selected=merge(retained+[n for n in rows if n["score"]>=0])[:100]
    added=sum(not any((canonical(n.get("url")) and canonical(n.get("url"))==canonical(m.get("url"))) or similar(n["title"],m["title"]) for m in retained) for n in selected)
    return selected, added

def main():
    now=dt.datetime.now(TZ)
    today=now.date()
    region=os.environ.get("COLLECT_REGION","all")
    mode=os.environ.get("COLLECT_MODE","full")
    if mode not in ("full","incremental") or region not in ("all","美国","中国"):
        raise SystemExit("Invalid collection parameters")
    sources=json.loads(Path("config/sources.json").read_text())
    for school in us_schools:
        sources.append(("美国",school[0],'"'+school[0]+'" (president OR provost OR chancellor OR "board chair") (appointed OR named OR elected OR resigns OR retires)'))
    for school in json.loads(Path("config/universities_cn.json").read_text()):
        sources.append(("中国",school,'"'+school+'" (校长 OR 党委书记 OR 院士 OR 杰青 OR 长江学者) (任命 OR 履新 OR 当选 OR 获奖 OR 突破)'))
    if region!="all": sources=[s for s in sources if s[0]==region]
    p=Path("news.json")
    old=json.loads(p.read_text()) if p.exists() else {}
    state=dict(old.get("checkpoints",{}))
    rows=[];success=0
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        futures={pool.submit(collect,s,cutoff_for(state,s,mode,today),now):s for s in sources}
        for f in concurrent.futures.as_completed(futures):
            s=futures[f]
            try:
                rows.extend(f.result());success+=1
                state[source_key(s)]=now.isoformat()
            except Exception as e: print("Feed error:",s[1],e)
    if not success: raise SystemExit("All feeds failed; preserving existing edition")
    for n in rows: n["score"]=editorial(n)
    selected,added=combine(old,rows,today)
    result={"updated":dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M ET"),"edition_date":str(today),"articles":selected,"checkpoints":state,"last_collection":{"mode":mode,"region":region,"request_id":os.environ.get("REQUEST_ID",""),"started_at":now.isoformat(),"added":added,"succeeded":success,"total":len(sources)}}
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    tmp.replace(p)
    print("Mode:",mode,"Successful feeds:",success,"/",len(sources),"New:",added,"Selected:",len(selected))

if __name__=="__main__":
    main()
