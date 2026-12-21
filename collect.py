import concurrent.futures, datetime as dt, hashlib, json, os
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo
from scripts.fetch import collect
from scripts.relevance import editorial, classify, hard_exclusion, us_schools, extra_east, scholars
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

def edition_eligible(n,today):
    if hard_exclusion(n):return False
    if n.get("edition_date",n.get("published","")[:10])!=str(today):return False
    # Publisher dates this particular report Dec 17; Google indexed it Dec 18.
    if str(today)=="2026-12-18" and "吉林大学" in n.get("title","") and "一天2篇Nature" in n.get("title",""):return False
    return True

def combine(old, rows, today, regional_target=15, maximum_total=100):
    retained=[]
    for n in old.get("articles",[]):
        if not edition_eligible(n,today): continue
        n=n.copy()
        if not n.get("editor_verified"):
            n["score"],n["category"],n["reason"]=classify(n)
        if n["score"]>=0: retained.append(n)
    ranked=merge(retained+[n for n in rows if n["score"]>=0 and edition_eligible(n,today)])
    # Reserve space for both regions, then fill the remaining slots by editorial rank.
    reserved={id(n) for r in ("中国","美国") for n in [x for x in ranked if x["region"]==r][:regional_target]}
    slots=max(0,maximum_total-len(reserved))
    chosen=reserved|{id(n) for n in [x for x in ranked if id(x) not in reserved][:slots]}
    selected=[n for n in ranked if id(n) in chosen][:maximum_total]
    added=sum(not any(same_story(n,m) for m in retained) for n in selected)
    return selected, added

def coverage_for(selected, rules):
    counts={r:sum(n["region"]==r for n in selected) for r in ("中国","美国")}
    target=rules["minimum_total"]
    regional_target=rules["regional_target"]
    deficits={r:max(0,regional_target-count) for r,count in counts.items()}
    return {"target":target,"regional_target":regional_target,"actual":len(selected),
            "shortfall":max(0,target-len(selected),sum(deficits.values())),
            "met":len(selected)>=target and not any(deficits.values()),"by_region":counts,"regional_shortfall":deficits}

def supplement_regions(selected, rules, region="all"):
    coverage=coverage_for(selected,rules)
    allowed=("中国","美国") if region=="all" else (region,)
    return [r for r in allowed if len(selected)<rules["minimum_total"] or coverage["regional_shortfall"][r]]

def main():
    now=dt.datetime.now(TZ)
    today=now.date()
    region=os.environ.get("COLLECT_REGION","all")
    mode=os.environ.get("COLLECT_MODE","full")
    if mode not in ("full","incremental") or region not in ("all","美国","中国"):
        raise SystemExit("Invalid collection parameters")
    sources=json.loads(Path("config/sources.json").read_text())
    quick=os.environ.get("COLLECT_PROFILE")=="core"
    for school in ([] if quick else us_schools+extra_east):
        name=school[0]
        sources.append(("美国",name,'"'+name+'" (president OR provost OR chancellor OR trustees) (appointed OR names OR named OR elected OR resigns OR retires OR "step down" OR "steps down" OR "stepping down" OR "contract extension" OR selected)'))
    for start in range(0,0 if quick else len(scholars),3):
        group=scholars[start:start+3]
        names=" OR ".join('"'+s["name"].replace('"','')+'"' for s in group)
        sources.append(("美国","学者动态 "+str(start//3+1),"("+names+") (elected OR appointed OR award OR academy OR \"highly cited\" OR laureate OR breakthrough OR resigned OR provost OR chancellor)"))
    for school in ([] if quick else json.loads(Path("config/universities_cn.json").read_text())):
        sources.append(("中国",school,'"'+school+'" (校长 OR 党委书记 OR 院士 OR 杰青 OR 长江学者) (任命 OR 履新 OR 当选 OR 获奖 OR 突破)'))
    sources=list({source_key(s):s for s in sources}.values())
    if region!="all": sources=[s for s in sources if s[0]==region]
    p=Path("news.json")
    old=json.loads(p.read_text()) if p.exists() else {}
    state=dict(old.get("checkpoints",{}))
    rows=[];success=0;failures=[];region_stats={}
    def run_batch(batch, full_day=False, lookback_hours=24):
        nonlocal success
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            futures={pool.submit(collect,s,None if full_day else cutoff_for(state,s,mode,today),now,lookback_hours):s for s in batch}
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
    run_batch(sources)
    for n in rows: n["score"],n["category"],n["reason"]=classify(n)
    curated=Path("config/editor-curated.json")
    if curated.exists():
        rows.extend(n for n in json.loads(curated.read_text()) if n.get("edition_date")==str(today) and n.get("editor_verified") and (region=="all" or n["region"]==region))
    rules=json.loads(Path("config/coverage.json").read_text())
    if region!="all":
        # The other language's last edition stays available until its own refresh.
        old=dict(old,articles=[dict(n,edition_date=str(today)) if n["region"]!=region else n for n in old.get("articles",[])])
    selected,added=combine(old,rows,today,rules["regional_target"],rules["maximum_total"])
    coverage_region="all" if os.environ.get("COVERAGE_FINAL_CHECK")=="1" else region
    needed=supplement_regions(selected,rules,coverage_region)
    initial_count=len(selected)
    already={source_key(s) for s in sources}
    supplemental=list({source_key(s):s for s in rules["supplemental_sources"] if s[0] in needed and source_key(s) not in already}.values())
    if supplemental:
        initial_rows=len(rows)
        print("Coverage supplement:",needed,"initial:",initial_count,"queries:",len(supplemental))
        run_batch(supplemental,full_day=True)
        for n in rows[initial_rows:]: n["score"],n["category"],n["reason"]=classify(n)
        selected,added=combine(old,rows,today,rules["regional_target"],rules["maximum_total"])
    # A quiet morning/weekend may have too few articles indexed in the past 24h.
    # Only deficit regions gain an explicitly dated 72h catch-up; never relax hard exclusions.
    catchup_regions=[r for r in (("中国","美国") if coverage_region=="all" else (coverage_region,)) if coverage_for(selected,rules)["regional_shortfall"][r]]
    catchup=[]
    if catchup_regions:
        catchup=[s for s in sources+supplemental if s[0] in catchup_regions]
        before=len(rows)
        run_batch(catchup,full_day=True,lookback_hours=72)
        for n in rows[before:]:
            n["score"],n["category"],n["reason"]=classify(n)
        # Fill only the missing regional quota, preserving the normal 24h edition.
        candidates=merge([n for n in rows[before:] if n["score"]>=0 and edition_eligible(n,today)])
        extras=[]
        for r in catchup_regions:
            missing=coverage_for(selected,rules)["regional_shortfall"][r]
            for n in candidates:
                if missing<=0: break
                if n["region"]==r and not any(same_story(n,m) for m in selected+extras):
                    n["catchup"]=True
                    extras.append(n);missing-=1
        selected,added=combine(old,selected+extras,today,rules["regional_target"],rules["maximum_total"])
    # Keep auditable screening totals, not just HTTP success counts.
    for r,stats in region_stats.items():
        candidates={n["title"]:n for n in rows if n["region"]==r}
        stats["unique_titles"]=len(candidates)
        stats["eligible_titles"]=sum(n["score"]>=0 for n in candidates.values())
        stats["rejections"]=dict(Counter(n["reason"] for n in candidates.values() if n["score"]<0))
        print("Screening:",r,json.dumps(stats,ensure_ascii=False))
        rejected=[n for n in candidates.values() if n["score"]<0 and n["reason"]=="与核心选题不符"]
        print("Rejected sample:",r,json.dumps([{"title":n["title"],"source":n["source"]} for n in rejected[:35]],ensure_ascii=False))
    if not success: raise SystemExit("All feeds failed; preserving existing edition")
    if not selected and old.get("articles") and old.get("edition_date")!=str(today):
        raise SystemExit("No eligible current-day articles; preserving previous edition")
    coverage=coverage_for(selected,rules)
    coverage.update({"before_supplement":initial_count,"supplemental_queries":len(supplemental),"supplemented_regions":needed,"lookback_hours":24,"catchup_regions":catchup_regions,"catchup_hours":72 if catchup else 0})
    if coverage["shortfall"]: print("::warning::Daily coverage below target after supplemental search:",coverage["shortfall"])
    regional_updates=dict(old.get("regional_updates",{}))
    for r in region_stats:
        regional_updates[r]={"updated":now.isoformat(),"count":sum(n["region"]==r for n in selected),"target":rules["regional_target"],"met":sum(n["region"]==r for n in selected)>=rules["regional_target"]}
    result={"regional_updates":regional_updates,"updated":dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M ET"),"edition_date":str(today),"articles":selected,"coverage":coverage,"checkpoints":state,"last_collection":{"mode":mode,"profile":"core" if quick else "full","region":region,"request_id":os.environ.get("REQUEST_ID",""),"started_at":now.isoformat(),"added":added,"succeeded":success,"total":len(sources)+len(supplemental)+len(catchup),"candidates":len(rows),"eligible":sum(n["score"]>=0 for n in rows),"region_stats":region_stats,"failed_sources":failures}}
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    tmp.replace(p)
    print("Mode:",mode,"Successful feeds:",success,"/",len(sources)+len(supplemental)+len(catchup),"New:",added,"Selected:",len(selected))

if __name__=="__main__":
    main()
