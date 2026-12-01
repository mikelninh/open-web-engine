"""One read-only provider visit per run; no repeated polling or application actions."""
import json, functools, threading
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
SOURCE="https://www.gewobag.de/fuer-mietinteressentinnen/mietangebote/?objekttyp%5B%5D=wohnung"
report={"home":{},"jobs":{},"scope":"single live visit per source; no submissions, no payment"}
server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT/"public")))
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    with sync_playwright() as p:
        b=p.chromium.launch()
        page=b.new_page()
        try:
            response=page.goto(SOURCE,wait_until="domcontentloaded",timeout=30000)
            if not response or response.status!=200:raise ValueError(f"Provider returned {response.status if response else 'no response'}")
            # No cookie acceptance or other clicks. Only capture visible content.
            code=(ROOT/"extension/housing.js").read_text().replace("export function ","function ")
            r=page.evaluate(code+";captureHomes()")
            # Verify each candidate's visible source link, title and exact evidence substrings separately from the adapter.
            checks=[]
            for row in r["rows"]:
                href=row["url"]
                a=page.locator("a[href]").evaluate_all("(els,url)=>els.filter(e=>e.href===url && e.getClientRects().length && /Mietangebot ansehen/i.test(e.innerText)).length",href)
                text=page.locator("body").inner_text()
                checks.append(bool(a and row["title"] in text and all(s.strip() in " ".join(text.split()) for s in row["evidence"].split(" | "))))
            report["home"]={"status":"pass" if r["rows"] and all(checks) else "not_verified","captured":len(r["rows"]),"verified":sum(checks),"observedLinks":r["observedLinks"],"rejected":r["rejected"],"capturedAt":r["capturedAt"],"source":r["source"],"reason":r["reason"],"sample":[{k:v for k,v in row.items() if k in ("title","rent","rooms","eligibility","url")} for row in r["rows"][:3]]}
        except Exception as e:report["home"]={"status":"blocked_or_failed","error":str(e)[:400]}
        try:
            page.goto(f"http://127.0.0.1:{server.server_port}/scout/")
            page.get_by_role("tab",name="02 · Find a job").click()
            page.click("#jobsearch")
            page.wait_for_function("!document.querySelector('#jobsearch').disabled",timeout=20000)
            status=page.locator("#jobstatus").inner_text()
            count=page.locator("#jobresults .result").count()
            report["jobs"]={"status":"pass" if count else "not_verified","renderedBerlinCandidates":count,"detail":status,"source":"Arbeitnow public feed first page","sampleTitles":page.locator("#jobresults .result h3").all_text_contents()[:3]}
        except Exception as e:report["jobs"]={"status":"blocked_or_failed","error":str(e)[:400]}
        b.close()
finally:server.shutdown();server.server_close()
Path("scout-live.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
print(json.dumps(report,indent=2,ensure_ascii=False))
raise SystemExit(0 if all(report[k].get("status")=="pass" for k in ("home","jobs")) else 1)
