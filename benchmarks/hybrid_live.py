"""Independent live hybrid routing benchmark, 100 fresh book detail tasks + replays.

No model is installed or silently substituted. Any model request is recorded as
an abstention. The historical comparison subset is the 20 cases used by v2.
References are retrieved separately, used for grading, never fed to the router.
"""
import json
import os
import statistics
import tempfile
import time
from pathlib import Path
import httpx
from benchmarks.live_baseline import PAGES, reference
from benchmarks.live_learning import make_task, passed
from owe.engine import origin, Store, run_task

OUTPUT=Path("hybrid-live.json")

def main():
    report={"method":"live_exact_navigation_hybrid_no_model","planned":100,
            "rows":[],"reference_errors":[],"status":"started"}
    def save():
        tmp=OUTPUT.with_suffix(".tmp")
        tmp.write_text(json.dumps(report,indent=2,ensure_ascii=False))
        tmp.replace(OUTPUT)
    save()
    os.environ["OWE_ALLOWED_ORIGINS"]=origin(PAGES[0])
    os.environ.pop("OWE_ALLOW_LOOPBACK",None)
    def abstain(*args):
        raise ValueError("model fallback requested; no model in deterministic coverage trial")
    with tempfile.TemporaryDirectory() as directory, httpx.Client(timeout=20,follow_redirects=False) as client:
        for url in PAGES:
            try:
                refs=reference(client,url)
                if len(refs)!=20:
                    raise ValueError("expected 20 products")
            except Exception as e:
                report["reference_errors"].append({"url":url,"error":str(e)[:300]})
                continue
            for index,expected in enumerate(refs):
                split="original10" if index in (3,13) else "additional10" if index in (6,16) else "new80"
                task=make_task(url,expected)
                task.routing="hybrid"
                store=Store(Path(directory)/"skills.sqlite")
                cold=run_task(task,store,planner=abstain)
                cold_pass=passed(cold,expected)
                warm=run_task(task,Store(store.path),planner=abstain) if cold_pass else None
                report["rows"].append({"catalogue":url,"index":index,"split":split,
                    "expected":expected,"cold":cold,"cold_pass":cold_pass,
                    "warm":warm,"warm_pass":passed(warm,expected) if warm else False})
                save()
                time.sleep(.15)
    rows=report["rows"]
    report["status"]="finished"
    report["summary"]={
        "fresh_executed":len(rows),
        "fresh_passed":sum(r["cold_pass"] for r in rows),
        "replay_executed":sum(r["warm"] is not None for r in rows),
        "replay_passed":sum(r["warm_pass"] for r in rows),
        "deterministic_actions":sum(r["cold"]["deterministic_actions"] for r in rows),
        "fallback_requests":sum(r["cold"]["model_calls"] for r in rows),
        "actual_model_inferences":0,
        "warm_fallback_requests":sum(r["warm"]["model_calls"] for r in rows if r["warm"] is not None),
        "original10_passed":sum(r["cold_pass"] for r in rows if r["split"]=="original10"),
        "additional10_passed":sum(r["cold_pass"] for r in rows if r["split"]=="additional10"),
        "new80_passed":sum(r["cold_pass"] for r in rows if r["split"]=="new80"),
        "not_executed":100-len(rows),
        "median_cold_seconds":statistics.median(r["cold"]["seconds"] for r in rows) if rows else None,
        "median_warm_seconds":statistics.median(r["warm"]["seconds"] for r in rows if r["warm"]) if any(r["warm"] for r in rows) else None
    }
    save()
    print(json.dumps({k:v for k,v in report.items() if k!="rows"},indent=2))
    return int(report["summary"]["fresh_passed"]!=100 or report["summary"]["replay_passed"]!=100)

if __name__=="__main__":
    raise SystemExit(main())
