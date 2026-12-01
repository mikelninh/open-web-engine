import json
from pathlib import Path
from playwright.sync_api import sync_playwright

def test_local_skill_extraction():
    root=Path(__file__).parents[1]
    core=(root/"extension/core.js").read_text().replace("export function ","function ")
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page()
        page.set_content("""<main><h1>Community jobs</h1><a href='https://example.com/job'>A role</a><a hidden href='https://example.com/private'>Hidden</a><p>€12.00</p><table><tr><th>Title</th></tr><tr><td>Engineer</td></tr></table><p id='learn'>Fresh value</p></main>""")
        page.evaluate(core+";window.scan=extract")
        assert page.evaluate("scan('links').rows")==[{"title":"A role","url":"https://example.com/job"}]
        assert page.evaluate("scan('prices').rows")[0]["price"]=="€12.00"
        assert len(page.evaluate("scan('tables').rows"))==2
        assert page.evaluate("scan('outline').rows")[0]["title"]=="Community jobs"
        page.evaluate("()=>{const r=document.createRange();r.selectNodeContents(document.querySelector('#learn'));getSelection().removeAllRanges();getSelection().addRange(r)}")
        skill=page.evaluate("scan('teach')")
        assert skill["rows"]==[{"text":"Fresh value"}]
        page.locator("#learn").evaluate("(e)=>e.textContent='Updated value'")
        assert page.evaluate("(s)=>scan('field',s).rows",skill["selector"])==[{"text":"Updated value"}]
        assert page.evaluate("scan('field','input').rows")==[]
        browser.close()
