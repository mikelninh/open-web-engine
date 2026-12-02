"""Matched fixture comparison: axe alone vs axe + explicit journey contracts.

Each scenario contains exactly one deliberately planted defect, or is a clean
control. All fixtures authored for this test; results do not estimate real-world
recall or imply superiority to full QA suites.
"""
import argparse,json,time,statistics
from pathlib import Path
from playwright.sync_api import sync_playwright
from .journeys import check_journey

SCENARIOS=[
("clean","none"),("unnamed","axe"),("no_open","journey"),
("stale_expanded","journey"),("wrong_destination","journey"),
("no_escape","journey"),("lost_focus","journey"),("missing_target","journey"),
("starts_open","journey")]
CONTRACT={"toggle":"#menu","panel":"#panel","target":"#contact","href":"/kontakt/"}
def fixture(scenario,variant):
    label="" if scenario=="unnamed" else ' aria-label="Menü öffnen"'
    hidden="" if scenario=="starts_open" else " hidden"
    href="/falsches-ziel/" if scenario=="wrong_destination" else "/kontakt/"
    target='<a id="contact" href="'+href+'">Kontakt</a>' if scenario!="missing_target" else '<a href="/info/">Info</a>'
    open_code="" if scenario=="no_open" else 'panel.hidden=false;'
    expand_code="" if scenario=="stale_expanded" else 'menu.setAttribute("aria-expanded","true");'
    close_code="" if scenario=="no_escape" else 'panel.hidden=true;menu.setAttribute("aria-expanded","false");'
    focus_code='other.focus();' if scenario=="lost_focus" else 'menu.focus();'
    return f'''<!doctype html><html lang="de"><head><meta charset="utf-8"><title>Kontrollierte Navigation {variant}</title><style>body{{color:#111;background:white;font:18px sans-serif}}[hidden]{{display:none!important}}</style></head><body><main><h1>Navigation {variant}</h1><button id="menu"{label} aria-controls="panel" aria-expanded="false"><span aria-hidden="true">☰</span></button><nav id="panel" aria-label="Hauptnavigation"{hidden}>{target}</nav><button id="other">Weitere Informationen</button></main><script>const menu=document.querySelector('#menu'),panel=document.querySelector('#panel'),other=document.querySelector('#other');menu.addEventListener('click',()=>{{{open_code}{expand_code}}});document.addEventListener('keydown',e=>{{if(e.key==='Escape'){{{close_code}{focus_code}}}}});</script></body></html>'''
def run(axe):
    rows=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for scenario,kind in SCENARIOS:
            for width in (390,1440):
                page=browser.new_page(viewport={"width":width,"height":900})
                page.route("**/*",lambda r:r.abort())
                page.set_content(fixture(scenario,width))
                page.add_script_tag(path=str(axe))
                t=time.monotonic()
                violations=page.evaluate("""async()=>{const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});return r.violations.map(v=>v.id)}""")
                axe_seconds=time.monotonic()-t
                t=time.monotonic()
                journey=check_journey(page,CONTRACT)
                journey_seconds=time.monotonic()-t
                rows.append({"scenario":scenario,"width":width,"planted":kind!="none","kind":kind,
                  "axe":violations,"journey":journey,"axe_seconds":round(axe_seconds,4),"journey_seconds":round(journey_seconds,4)})
                page.close()
        browser.close()
    def metrics(mode):
        detects=lambda r:bool(r["axe"] or (mode=="guardian" and r["journey"]))
        tp=sum(r["planted"] and detects(r) for r in rows);fp=sum(not r["planted"] and detects(r) for r in rows)
        fn=sum(r["planted"] and not detects(r) for r in rows);tn=sum(not r["planted"] and not detects(r) for r in rows)
        return {"tp":tp,"fp":fp,"fn":fn,"tn":tn,"recall":tp/(tp+fn),"precision":tp/(tp+fp) if tp+fp else None}
    return {"scope":"18 authored offline fixture/viewports; 16 defective and 2 clean. Known labels, no independent holdout; not real-world estimates.",
      "baseline":metrics("axe"),"guardian":metrics("guardian"),
      "median_axe_seconds":statistics.median(r["axe_seconds"] for r in rows),
      "median_added_journey_seconds":statistics.median(r["journey_seconds"] for r in rows),"rows":rows}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--axe",required=True);p.add_argument("--out",default="guardian-utility.json");a=p.parse_args()
    result=run(Path(a.axe));Path(a.out).write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print("UTILITY_PROOF "+json.dumps({k:v for k,v in result.items() if k!="rows"}))
    print("UTILITY_CASES "+json.dumps([{"scenario":r["scenario"],"width":r["width"],"axe":r["axe"],"journey":[x["rule"] for x in r["journey"]]} for r in result["rows"]]))
    assert result["guardian"]["fp"]==0 and result["guardian"]["fn"]==0
    assert result["guardian"]["tp"]>result["baseline"]["tp"]
