"""Controlled reproduction of a shared menu component failure, not client production code."""
import argparse,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from .audit import finding, VIEWPORTS
from .gate import assess

def document(state,index):
    # No external resources, client HTML, or network. A known defect and a minimal correction.
    label=' aria-label="Menü öffnen"' if state!="before" else ""
    extra='<button id="new-control"></button>' if state=="regression" and index==2 else ""
    return f'<!doctype html><html lang="de"><head><title>Seite {index}</title></head><body><main><h1>Seite {index}</h1><button id="burger-menu"{label}><span aria-hidden="true">☰</span></button>{extra}</main></body></html>'
def evaluate(axe_path):
    profile={"urls":[f"fixture://page/{i}" for i in range(1,6)],"viewports":VIEWPORTS,"rule":"button-name","axe_version":"4.10.3"}
    reports={}
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for state in ("before","fixed","regression"):
            report={"profile":profile,"findings":[],"coverage":[],"errors":[]}
            start=time.monotonic()
            for i,url in enumerate(profile["urls"],1):
                for name,viewport in VIEWPORTS.items():
                    ctx=browser.new_context(viewport=viewport,service_workers="block")
                    ctx.route("**/*",lambda r:r.abort())
                    try:
                        page=ctx.new_page();page.set_content(document(state,i))
                        page.add_script_tag(path=str(axe_path))
                        r=page.evaluate("""async()=>{let r=await axe.run(document,{runOnly:{type:'rule',values:['button-name']}});return {violations:r.violations.map(v=>({id:v.id,impact:v.impact,targets:v.nodes.map(n=>n.target)})),passes:r.passes.map(x=>x.id)}}""")
                        if "button-name" in r["passes"] or r["violations"]:
                            report["coverage"].append(url+"|"+name+"|axe-button-name")
                        for v in r["violations"]:
                            report["findings"].append(finding("axe-"+v["id"],url,name,v["impact"],"Unnamed button",str(len(v["targets"]))+" unnamed elements","Add meaningful accessible name","Development",sorted(json.dumps(t) for t in v["targets"])))
                    finally:ctx.close()
            report["seconds"]=round(time.monotonic()-start,3);reports[state]=report
        browser.close()
    result={"scope":"Synthetic component reproduction, 5 pages × 2 viewports × 3 states. Not a client production fix.","reports":reports,
            "fix_gate":assess(reports["before"],reports["fixed"]),"regression_gate":assess(reports["fixed"],reports["regression"])}
    assert len(reports["before"]["findings"])==10
    assert len(reports["fixed"]["findings"])==0
    assert len(reports["regression"]["findings"])==2
    assert len(result["fix_gate"]["delta"]["not_observed_again"])==10
    assert result["fix_gate"]["decision"]=="pass"
    assert result["regression_gate"]["decision"]=="block"
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--axe",required=True);p.add_argument("--out",default="guardian-release-proof.json");a=p.parse_args()
    r=evaluate(Path(a.axe));Path(a.out).write_text(json.dumps(r,indent=2))
    print("RELEASE_PROOF "+json.dumps({"scope":r["scope"],"before":len(r["reports"]["before"]["findings"]),"fixed":len(r["reports"]["fixed"]["findings"]),"regression":len(r["reports"]["regression"]["findings"]),"coverage":[len(v["coverage"]) for v in r["reports"].values()],"fix_gate":r["fix_gate"]["decision"],"regression_gate":r["regression_gate"]["decision"]}))
