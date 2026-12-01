import json, threading, functools, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
SOURCE="https://www.gewobag.de/fuer-mietinteressentinnen/mietangebote/?objekttyp%5B%5D=wohnung"
FEED="https://www.arbeitnow.com/api/job-board-api"

def test_scout_ui():
    handler=functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT/"public"))
    server=ThreadingHTTPServer(("127.0.0.1",0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            b=p.chromium.launch()
            page=b.new_page(accept_downloads=True)
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            data=[{"title":"Test apartment","url":"https://www.gewobag.de/test-one","location":"Berlin/Spandau","rent":900,"rentMinimum":True,"rooms":2,"eligibility":"unknown"},{"title":"Restricted apartment","url":"https://www.gewobag.de/test-two","location":"Berlin","rent":700,"rooms":2,"eligibility":"restricted_or_check"},{"title":"Over budget","url":"https://www.gewobag.de/test-three","location":"Berlin","rent":1500,"rooms":2}]
            def upload(rows,at):
                payload={"version":1,"kind":"homes","source":SOURCE,"capturedAt":at,"rows":rows}
                page.locator("#homefile").set_input_files({"name":"capture.json","mimeType":"application/json","buffer":json.dumps(payload).encode()})
                page.wait_for_function("document.querySelector('#homestatus').textContent.includes('candidates')")
            page.goto(f"http://127.0.0.1:{server.server_port}/scout/")
            page.select_option("#wbs","no")
            upload(data,"2026-01-01T10:00:00Z")
            assert page.locator("#homeresults .result").count()==1
            assert "starting rent" in page.locator("#homeresults").inner_text()
            page.click("#savehome")
            page.wait_for_function("document.querySelector('#homestatus').textContent.includes('Saved')")
            upload([dict(data[0],rent=950)],"2026-01-02T10:00:00Z")
            page.get_by_role("tab",name="03 · Watch changes").click()
            page.click("#comparehome")
            assert "1 changed" in page.locator("#watchstatus").inner_text()
            page.route(FEED,lambda route:route.fulfill(json={"data":[{"title":"Engineer","company_name":"Test Co","location":"Berlin","remote":False,"url":"https://www.arbeitnow.com/jobs/test","created_at":1760000000},{"title":"Engineer","company_name":"Elsewhere","location":"Munich","remote":False,"url":"https://www.arbeitnow.com/jobs/else"}]},headers={"Access-Control-Allow-Origin":"*"}))
            page.get_by_role("tab",name="02 · Find a job").click()
            page.fill("#query","Engineer")
            page.click("#jobsearch")
            page.wait_for_selector("#jobresults .result")
            assert page.locator("#jobresults .result").count()==1
            assert "Test Co" in page.locator("#jobresults").inner_text()
            page.select_option("#pilotout","Found a relevant lead")
            with page.expect_download() as download:page.click("#feedback")
            assert download.value.suggested_filename=="openweb-pilot-feedback.json"
            assert not errors,errors
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            b.close()
    finally:server.shutdown();server.server_close()

def test_housing_capture_fixture():
    # Synthetic layout test: not a real listing or proof of market availability.
    code=(ROOT/"extension/housing.js").read_text().replace("export function ","function ")
    with sync_playwright() as p:
        b=p.chromium.launch();page=b.new_page()
        page.route(SOURCE,lambda route:route.fulfill(content_type="text/html; charset=utf-8",body="""<main><article><h3>2 Zimmer ohne WBS</h3><p>13593 Berlin/Spandau</p><p>Fläche 2 Zimmer 62,36 m²</p><p>Gesamtmiete ab 902,65€</p><a href="/detail/one">Mietangebot ansehen</a></article><article><h3>WBS 180</h3><p>Fläche 3 Zimmer 70,00 m²</p><p>Gesamtmiete ab 1.019,98€</p><a href="/detail/two">Mietangebot ansehen</a></article><article><h3>Unknown rent</h3><a href="/detail/three">Mietangebot ansehen</a></article></main>"""))
        page.goto(SOURCE)
        result=page.evaluate(code+";captureHomes()")
        assert result["observedLinks"]==3 and result["rejected"]==1
        assert [(r["rent"],r["rooms"],r["eligibility"]) for r in result["rows"]]==[(902.65,2,"no_wbs_explicit"),(1019.98,3,"restricted_or_check")]
        assert all(r["rentMinimum"] for r in result["rows"])
        b.close()

def test_installed_extension_workspace(tmp_path):
    with sync_playwright() as p:
        directory=str(ROOT/"extension")
        ctx=p.chromium.launch_persistent_context(str(tmp_path/"profile"),channel="chromium",headless=True,args=["--disable-extensions-except="+directory,"--load-extension="+directory])
        try:
            page=ctx.pages[0]
            page.goto("chrome://extensions/")
            page.wait_for_function("""()=>{const m=document.querySelector('extensions-manager');const l=m?.shadowRoot?.querySelector('extensions-item-list');return !!l?.shadowRoot?.querySelector('extensions-item')}""")
            extension_id=page.evaluate("""()=>{const l=document.querySelector('extensions-manager').shadowRoot.querySelector('extensions-item-list');const items=[...l.shadowRoot.querySelectorAll('extensions-item')];const item=items.find(i=>i.data?.name?.includes('Open Web'));return item?.data?.id||item?.id}""")
            assert extension_id
            url=f"chrome-extension://{extension_id}/scout.html"
            page.goto(url)
            page.wait_for_function("typeof chrome.storage.session !== 'undefined'")
            capture={"version":1,"kind":"homes","source":SOURCE,"capturedAt":"2026-01-01T10:00:00Z","rows":[{"title":"Test capture","url":"https://www.gewobag.de/test-one","location":"Berlin","rent":900,"rentMinimum":True,"rooms":2}]}
            page.evaluate("d=>chrome.storage.session.set({homeCapture:d})",capture)
            page.reload()
            page.wait_for_selector("#homeresults .result")
            assert "Test capture" in page.locator("#homeresults").inner_text()
            assert page.evaluate("async()=>!(await chrome.storage.session.get('homeCapture')).homeCapture")
        finally:ctx.close()
