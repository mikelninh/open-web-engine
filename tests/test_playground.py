import os
from pathlib import Path
from playwright.sync_api import sync_playwright

def test_standalone_playground():
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.getenv('OWE_CHROMIUM') or None,headless=True)
        try:
            page=b.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.set_content((Path(__file__).parents[1]/'public/index.html').read_text())
            page.locator('#reset').click()
            for i,expected in enumerate(['2','0','2','0'],1):
                if i==3:page.locator('#change').click()
                page.locator('#run').click()
                assert page.locator('#calls').inner_text()==expected
                assert page.locator('#runs').inner_text()==str(i)
                assert f'€{11+i}' in page.locator('#trace').inner_text()
                if i==3:assert 'Quarantine' in page.locator('#trace').inner_text()
            assert not errors
            page.screenshot(path='/tmp/owe-playground.png',full_page=True)
        finally:b.close()
