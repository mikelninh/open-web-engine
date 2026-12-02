"""Release quality gate. Compare compatible evidence, never turn absent coverage into a pass."""
import argparse,json
from pathlib import Path
from .audit import compare
def assess(old,new):
    delta=compare(old,new)
    missing=sorted(set(old["coverage"])-set(new["coverage"]))
    blockers=[f for f in delta["new"]+delta["changed"] if f["level"] in ("critical","serious","confirmed")]
    incomplete=bool(missing or new.get("errors") or delta["uncomparable"])
    return {"decision":"block" if blockers else "review_required" if incomplete else "pass",
            "blocking_findings":blockers,"missing_coverage":missing,"delta":delta,
            "note":"Pass means no newly observed high-impact regression within compared checks; not full compliance or release approval."}
def main():
    p=argparse.ArgumentParser();p.add_argument("baseline");p.add_argument("candidate");p.add_argument("--out",default="gate.json");a=p.parse_args()
    result=assess(json.loads(Path(a.baseline).read_text()),json.loads(Path(a.candidate).read_text()))
    Path(a.out).write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print("GATE",result["decision"])
    return {"pass":0,"block":1,"review_required":2}[result["decision"]]
if __name__=="__main__":raise SystemExit(main())
