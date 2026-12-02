"""Read-only, explicit interaction contracts for authorised staging or fixtures."""
from playwright.sync_api import Page
def check_journey(page:Page, contract:dict)->list[dict]:
    """Exercise a named menu, its content and keyboard exit. Never submit forms."""
    failures=[]
    def expect(rule, condition, evidence):
        if not condition:failures.append({"rule":rule,"evidence":evidence})
    toggle=page.locator(contract["toggle"])
    panel=page.locator(contract["panel"])
    target=page.locator(contract["target"])
    if toggle.count()!=1 or panel.count()!=1 or target.count()!=1:
        return [{"rule":"contract_target","evidence":"Expected exactly one toggle, panel and target."}]
    expect("initial_state",not panel.is_visible(),"Panel must start closed.")
    toggle.focus()
    page.keyboard.press("Enter")
    opened=panel.is_visible()
    expect("menu_open",opened,"Enter did not reveal the menu.")
    expect("expanded_state",toggle.get_attribute("aria-expanded")=="true","aria-expanded must reflect open state.")
    expect("target_visible",target.is_visible(),"Required navigation target is not visible after opening.")
    expect("target_destination",target.get_attribute("href")==contract["href"],"Required navigation target has unexpected href.")
    page.keyboard.press("Escape")
    expect("menu_close",not panel.is_visible(),"Escape did not close the menu.")
    expect("focus_return",toggle.evaluate("(e)=>e===document.activeElement"),"Focus did not return to menu toggle.")
    expect("collapsed_state",toggle.get_attribute("aria-expanded")=="false","aria-expanded must reflect closed state.")
    return failures
