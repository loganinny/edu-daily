import concurrent.futures, datetime as dt, hashlib, json, os
from pathlib import Path
from zoneinfo import ZoneInfo
from scripts.fetch import collect
from scripts.relevance import editorial, classify, us_schools, extra_east, scholars
from scripts.deduplicate import merge, canonical, similar, same_story

TZ=ZoneInfo("America/New_York")

def source_key(s):
    return hashlib.sha256(json.dumps(s,ensure_ascii=False).encode()).hexdigest()[:24]

def cutoff_for(state, source, mode, today):
    if mode!="incremental": return None
    try:
        value=dt.datetime.fromisoformat(state.get(source_key(source),""))
        return value-dt.timedelta(hours=6) if value.tzinfo and value.astimezone(TZ).date()==today else None
    except (TypeError,ValueError):
        return None

def combine(old, rows, today):
    retained=[]
    for n in old.get("articles",[]):
        if n.get("edition_date",n.get("published","")[:10])!=str(today): continue
        n=n.copy()
        if not n.get("editor_verified"):
            n["score"],n["category"],n["reason"]=classify(n)
        if n["score"]>=0: retained.append(n)
    selected=merge(retained+[n for n in rows if n["score"]>=0])[:100]
    added=sum(not any(same_story(n,m) for m in retained) for n in selected)
    return selected, added

def main():
    now=dt.datetime.now(TZ)
    today=now.date()
    region=os.environ.get("COLLECT_REGION","all")
    mode=os.environ.get("COLLECT_MODE","full")
    if mode not in ("full","incremental") or region not in ("all","美国","中国"):
        raise SystemExit("Invalid collection parameters")
    sources=json.loads(Path("config/sources.json").read_text())
    for school in us_schools+extra_east:
        name=school[0]
        sources.append(("美国",name,'"'+name+'" (president OR provost OR chancellor OR trustees) (appointed OR names OR elected OR resigns OR retires OR "steps down" OR "contract extension" OR selected)'))
    for start in range(0,len(scholars),3):
        group=scholars[start:start+3]
        names=" OR ".join('"'+s["name"].replace('"','')+'"' for s in group)
        sources.append(("美国","学者动态 "+str(start//3+1),"("+names+") (elected OR appointed OR award OR academy OR \"highly cited\" OR laureate OR breakthrough OR resigned OR provost OR chancellor)"))
    for school in json.loads(Path("config/universities_cn.json").read_text()):
        sources.append(("中国",school,'"'+school+'" (校长 OR 党委书记 OR 院士 OR 杰青 OR 长江学者) (任命 OR 履新 OR 当选 OR 获奖 OR 突破)'))
    sources=list({source_key(s):s for s in sources}.values())
    if region!="all": sources=[s for s in sources if s[0]==region]
    p=Path("news.json")
    old=json.loads(p.read_text()) if p.exists() else {}
    state=dict(old.get("checkpoints",{}))
    rows=[];success=0;failures=[];region_stats={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        futures={pool.submit(collect,s,cutoff_for(state,s,mode,today),now):s for s in sources}
        for f in concurrent.futures.as_completed(futures):
            s=futures[f]
            try:
                found=f.result();rows.extend(found);success+=1
                stats=region_stats.setdefault(s[0],{"successful":0,"failed":0,"candidates":0});stats["successful"]+=1;stats["candidates"]+=len(found)
                state[source_key(s)]=now.isoformat()
            except Exception as e:
                print("Feed error:",s[1],e)
                failures.append({"region":s[0],"source":s[1],"error":str(e)[:140]})
                region_stats.setdefault(s[0],{"successful":0,"failed":0,"candidates":0})["failed"]+=1
    if not success: raise SystemExit("All feeds failed; preserving existing edition")
    for n in rows: n["score"],n["category"],n["reason"]=classify(n)
    curated=Path("config/editor-curated.json")
    if curated.exists():
        rows.extend(n for n in json.loads(curated.read_text()) if n.get("edition_date")==str(today) and n.get("editor_verified") and (region=="all" or n["region"]==region))
    selected,added=combine(old,rows,today)
    result={"updated":dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M ET"),"edition_date":str(today),"articles":selected,"checkpoints":state,"last_collection":{"mode":mode,"region":region,"request_id":os.environ.get("REQUEST_ID",""),"started_at":now.isoformat(),"added":added,"succeeded":success,"total":len(sources),"candidates":len(rows),"eligible":sum(n["score"]>=0 for n in rows),"region_stats":region_stats,"failed_sources":failures}}
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    tmp.replace(p)
    print("Mode:",mode,"Successful feeds:",success,"/",len(sources),"New:",added,"Selected:",len(selected))

if __name__=="__main__":
    main()
