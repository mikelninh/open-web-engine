"""Mixed live routing trial: exact navigation, real model fallback, second domain.
Fixed positions, separate HTTP oracle, no learned answers or paid API.
"""
import json, os, tempfile, time
from pathlib import Path
from urllib.parse import urljoin
from collections import Counter
import httpx
from bs4 import BeautifulSoup
from benchmarks.live_baseline import PAGES, reference
from benchmarks.live_learning_v2 import ModelPlanner, make_task
from owe.engine import origin, Store, Task, run_task

QUOTES="https://quotes.toscrape.com/"
OUTPUT=Path("hybrid-mixed.json")

def get_html(client,url,base):
    if origin(url)!=origin(base):raise ValueError("unexpected reference origin")
    r=client.get(url)
    r.raise_for_status()
    return BeautifulSoup(r.content,"html.parser")

def quote_task(client,page):
    url=QUOTES if page==1 else urljoin(QUOTES,f"page/{page}/")
    start=get_html(client,url,QUOTES)
    link=start.select_one("li.next a")
    if link is None:raise ValueError("missing next link")
    label=link.get_text(" ",strip=True)
    target=urljoin(url,link["href"])
    next_page=get_html(client,target,QUOTES)
    q=next_page.select_one(".quote")
    expected={"quote":q.select_one(".text").get_text(strip=True),"author":q.select_one(".author").get_text(strip=True)}
    task=Task.model_validate({"url":url,"goal":f"Open the link titled {label!r}.",
        "max_steps":1,"contract":{"selector":".quote .author","contains":expected["author"],
        "fields":{"quote":".quote .text","author":".quote .author"},"expected":expected}})
    return task,expected,target

def main():
    report={"method":"mixed_live_hybrid","planned":15,"rows":[],"reference_errors":[],"status":"started"}
    def save():
        tmp=OUTPUT.with_suffix(".tmp")
        tmp.write_text(json.dumps(report,indent=2,ensure_ascii=False));tmp.replace(OUTPUT)
    save()
    os.environ["OWE_ALLOWED_ORIGINS"]=",".join([origin(PAGES[0]),origin(QUOTES)])
    os.environ.pop("OWE_ALLOW_LOOPBACK",None)
    try:
        cases=[]
        with httpx.Client(timeout=20,follow_redirects=False) as client:
            for page,url in enumerate(PAGES,1):
                try:
                    refs=reference(client,url)
                    if len(refs)!=20:raise ValueError("expected 20 items")
                    for index,group in [(2,"exact_book"),(12,"paraphrased_book")]:
                        e=refs[index];t=make_task(url,e);t.routing="hybrid"
                        if group=="paraphrased_book":t.goal=f"Navigate to the product detail for the book named {e['title']!r}."
                        cases.append((f"{group}-{page}",group,t,{"title":e["title"],"price":e["price"]},e["detail"]))
                except Exception as e:report["reference_errors"].append({"page":url,"error":str(e)[:250]})
            for page in range(1,6):
                try:
                    t,e,target=quote_task(client,page)
                    cases.append((f"quote-next-{page}","exact_quotes",t,e,target))
                except Exception as e:report["reference_errors"].append({"quote_page":page,"error":str(e)[:250]})
        planner=ModelPlanner()
        report["model_revision"]=planner.revision
        def fallback(t,obs,trace):
            if origin(t.url)!=origin(PAGES[0]):
                raise ValueError("book link model is not a generic planner; quotes abstention")
            return planner(t,obs,trace)
        def passed(r,e,target):
            return bool(r and r.get("status")=="succeeded" and r.get("data")==e and r.get("evidence",{}).get("url")==target)
        with tempfile.TemporaryDirectory() as d:
            for case,group,t,expected,target in cases:
                store=Store(Path(d)/(case+".sqlite"))
                index=len(planner.generations)
                cold=run_task(t,store,planner=fallback)
                ok=passed(cold,expected,target)
                warm=run_task(t,Store(store.path),planner=fallback) if ok else None
                report["rows"].append({"case":case,"group":group,"goal":t.goal,
                    "expected":expected,"required_url":target,"cold":cold,"cold_pass":ok,
                    "warm":warm,"warm_pass":passed(warm,expected,target),
                    "actual_model_inferences":len(planner.generations)-index,
                    "generations":planner.generations[index:]})
                save();time.sleep(.15)
        report["status"]="finished"
    except Exception as e:
        report["status"]="infrastructure_error";report["error"]=str(e)[:1000]
    rows=report["rows"]
    report["summary"]={"executed":len(rows),"passed":sum(r["cold_pass"] for r in rows),
        "replay_executed":sum(r["warm"] is not None for r in rows),
        "replay_passed":sum(r["warm_pass"] for r in rows),
        "actual_model_inferences":sum(r["actual_model_inferences"] for r in rows),
        "warm_model_calls":sum(r["warm"]["model_calls"] for r in rows if r["warm"] is not None),
        "groups":{g:{"executed":sum(r["group"]==g for r in rows),
                     "passed":sum(r["group"]==g and r["cold_pass"] for r in rows),
                     "deterministic_actions":sum(r["cold"]["deterministic_actions"] for r in rows if r["group"]==g),
                     "fallback_requests":sum(r["cold"]["model_calls"] for r in rows if r["group"]==g)}
                  for g in ("exact_book","paraphrased_book","exact_quotes")}}
    save();print(json.dumps({k:v for k,v in report.items() if k!="rows"},indent=2))
    return int(report["status"]!="finished" or report["summary"]["passed"]!=15 or report["summary"]["replay_passed"]!=15)
if __name__=="__main__":
    raise SystemExit(main())
