import concurrent.futures, datetime as dt, hashlib, json, os
from collections import Counter
from pathlib import Path
from scripts.edition import EASTERN as TZ, publication_day, target_day, scheduled_region
from scripts.campuses import SCHOOLS, IVY, campus_sources, campus_tags
from scripts.fetch import collect
from scripts.verify_publication import publisher_host, verify_index_rows
from scripts.relevance import classify, hard_exclusion, us_schools, extra_east, scholars
from scripts.deduplicate import merge, same_story


def source_key(s):
    return hashlib.sha256(json.dumps(s,ensure_ascii=False).encode()).hexdigest()[:24]

def cutoff_for(state, source, mode, today):
    if mode == "incremental":
        try:
            value = dt.datetime.fromisoformat(state.get(source_key(source), ""))
            if value.tzinfo and value.astimezone(TZ).date() == today:
                return value
        except (TypeError, ValueError):
            pass
    return None

def edition_eligible(n,today):
    if hard_exclusion(n):return False
    if publication_day(n) != today or publisher_host(n.get("url")) == "news.google.com": return False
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
    for n in selected:
        n["edition_date"] = n["publication_date"] = today.isoformat()
        n.pop("catchup", None)
        n.pop("lookback_hours", None)
        if n.get("region") == "美国":
            n["campuses"] = campus_tags(n)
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
    now = dt.datetime.now(TZ)
    target = target_day(now)
    region = os.environ.get("COLLECT_REGION", "all")
    mode = os.environ.get("COLLECT_MODE", "full")
    if mode not in ("full", "incremental") or region not in ("all", "美国", "中国"):
        raise SystemExit("Invalid collection parameters")
    p = Path("news.json")
    old = json.loads(p.read_text()) if p.exists() else {}
    same_edition = old.get("publication_day") == target.isoformat()
    region = scheduled_region(region, old, target, os.environ.get("GITHUB_EVENT_NAME") == "schedule")
    print("Edition:", target, "region:", region, "mode:", mode)
    sources = json.loads(Path("config/sources.json").read_text())
    quick = os.environ.get("COLLECT_PROFILE") == "core"
    campus_queries = list(campus_sources())
    sources.extend(campus_queries)
    if not quick:
        for group in us_schools + extra_east:
            name = group[0]
            if name not in SCHOOLS:
                sources.append(("美国", name, f'"{name}" (president OR provost OR chancellor OR trustees) (appointed OR named OR elected OR resigns OR retires OR "steps down")'))
        for start in range(0, len(scholars), 3):
            names = " OR ".join('"' + s["name"].replace('"', '') + '"' for s in scholars[start:start+3])
            sources.append(("美国", f"学者动态 {start // 3 + 1}", f'({names}) (elected OR appointed OR award OR academy OR "highly cited" OR laureate OR breakthrough OR resigned OR provost OR chancellor)'))
        for school in json.loads(Path("config/universities_cn.json").read_text()):
            sources.append(("中国", school, f'"{school}" (校长 OR 党委书记 OR 院士 OR 杰青 OR 长江学者) (任命 OR 履新 OR 当选 OR 获奖 OR 突破)'))
    sources = list({source_key(s): s for s in sources if region == "all" or s[0] == region}.values())
    state = dict(old.get("checkpoints", {})) if same_edition else {}
    campus_status = dict(old.get("coverage", {}).get("campus_checks", {})) if same_edition else {}
    campus_keys = {source_key(s): s[1] for s in campus_queries}
    rows, failures, region_stats = [], [], {}
    success = 0
    raw_titles = {}
    publisher_counts = {}
    seen_search = set()

    def run_batch(batch):
        nonlocal success
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            futures = {pool.submit(collect, s, cutoff_for(state, s, mode, now.date()), now): s for s in batch}
            for future in concurrent.futures.as_completed(futures):
                s = futures[future]
                key = source_key(s)
                stats = region_stats.setdefault(s[0], {"successful": 0, "failed": 0, "candidates": 0,
                                                       "confirmed_index_titles": 0, "unconfirmed_index_titles": 0,
                                                       "direct_candidates": 0, "rejected_before_verification": 0})
                try:
                    found = future.result()
                except Exception as error:
                    failures.append({"region": s[0], "source": s[1], "error": str(error)[:140]})
                    stats["failed"] += 1
                    if key in campus_keys:
                        campus_status[campus_keys[key]] = {"ok": False}
                    continue
                if key in campus_keys:
                    campus_status[campus_keys[key]] = {"ok": True, "candidates": len(found)}
                if s[2].startswith("https://"):
                    publisher_counts[s[1]] = len(found)
                for n in found:
                    n["score"], n["category"], n["reason"] = classify(n)
                    key_title = (n["source_url"], n["title"])
                    scores = raw_titles.setdefault(s[0], {})
                    scores[key_title] = max(n["score"], scores.get(key_title, -1))
                    if publisher_host(n.get("url")) == "news.google.com" and n["score"] >= 0 and key_title not in seen_search:
                        seen_search.add(key_title)
                        sample = [s[0], n["source"], n["title"][:135]]
                        print("Index candidate", json.dumps(sample, ensure_ascii=False).replace("##[", "# ["))
                    stats["direct_candidates"] += int(publisher_host(n.get("url")) != "news.google.com")
                    stats["rejected_before_verification"] += int(n["score"] < 0)
                rows.extend(found)
                stats["successful"] += 1
                stats["candidates"] += len(found)
                state[key] = now.isoformat()
                success += 1

    run_batch(sources)
    curated = Path("config/editor-curated.json")
    if curated.exists():
        rows.extend(n for n in json.loads(curated.read_text()) if n.get("editor_verified")
                    and publication_day(n) == target and (region == "all" or n["region"] == region))
    known = [n for n in old.get("articles", []) if edition_eligible(n, target)]
    rows, unverified = verify_index_rows(rows, target, known, region_stats)
    rules = json.loads(Path("config/coverage.json").read_text())
    selected, added = combine(old, rows, target, rules["regional_target"], rules["maximum_total"])
    initial_count = len(selected)
    needed = supplement_regions(selected, rules, "all" if os.environ.get("COVERAGE_FINAL_CHECK") == "1" else region)
    already = {source_key(s) for s in sources}
    supplemental = [s for s in rules["supplemental_sources"] if s[0] in needed and source_key(s) not in already]
    if supplemental:
        start = len(rows)
        run_batch(supplemental)
        verified, skipped = verify_index_rows(rows[start:], target, rows[:start] + known, region_stats)
        unverified += skipped
        rows[start:] = verified
        selected, added = combine(old, rows, target, rules["regional_target"], rules["maximum_total"])
    print("Publisher inputs (dated rows):", json.dumps(publisher_counts, ensure_ascii=False, sort_keys=True))
    print("Source errors:", json.dumps(failures[:40], ensure_ascii=False).replace("##[", "# ["))
    for r, stats in region_stats.items():
        scores = raw_titles.get(r, {})
        stats["distinct_candidates"] = len(scores)
        stats["distinct_screened_in"] = sum(score >= 0 for score in scores.values())
        candidates = {n["title"]: n for n in rows if n["region"] == r}
        stats["unique_titles"] = len(candidates)
        stats["eligible_titles"] = sum(n["score"] >= 0 for n in candidates.values())
        stats["rejections"] = dict(Counter(n["reason"] for n in candidates.values() if n["score"] < 0))
        print("Screening:", r, stats)
        # Sample primary stories in the collection log only. No rejected rows enter the edition.
        for article in [n for n in candidates.values() if n["score"] < 0][:10]:
            sample = [r, article["source"], article["reason"], article["title"][:160]]
            print("Editorial sample", json.dumps(sample, ensure_ascii=False).replace("##[", "# ["))
    if not success:
        print("::warning::All feeds failed. Only previously verified stories from the target day may be shown.")
    coverage = coverage_for(selected, rules)
    coverage.update({"before_supplement": initial_count, "supplemental_queries": len(supplemental),
                     "unconfirmed_index_titles": unverified, "supplemented_regions": needed, "campus_checks": campus_status,
                     "ranked_schools": len(SCHOOLS), "ivy_checked": sum(campus_status.get(n, {}).get("ok", False) for n in IVY)})
    regional_updates = dict(old.get("regional_updates", {})) if same_edition else {}
    for r, stats in region_stats.items():
        count = coverage["by_region"][r]
        if count < rules["regional_target"]:
            print(f"::warning::{r} {target} 仅核实 {count}/{rules['regional_target']} 条，请检查信源及核验统计")
        regional_updates[r] = {"updated": now.isoformat(), "stats": stats, "count": count, "target": rules["regional_target"],
                               "met": count >= rules["regional_target"] and bool(stats["successful"])}
    result = {"edition_date": target.isoformat(), "publication_day": target.isoformat(),
              "updated": dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M ET"),
              "articles": selected, "regional_updates": regional_updates, "coverage": coverage, "checkpoints": state,
              "last_collection": {"mode": mode, "profile": "core" if quick else "full", "region": region,
                                  "request_id": os.environ.get("REQUEST_ID", ""), "started_at": now.isoformat(),
                                  "added": added, "succeeded": success, "total": len(sources) + len(supplemental),
                                  "candidates": len(rows), "eligible": sum(n["score"] >= 0 for n in rows),
                                  "region_stats": region_stats, "failed_sources": failures}}
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    tmp.replace(p)
    print(f"Publication day {target}: {len(selected)} stories, {added} new, {len(failures)} failed sources")


if __name__ == "__main__":
    main()
