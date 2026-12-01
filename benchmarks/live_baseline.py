"""Deterministic public-web baseline, not an OWE agent benchmark.
Independent HTTP/BeautifulSoup references, Chromium browser observations.
50 listing cases and 50 detail-page cases, all read-only.
"""
import json
import time
from urllib.parse import urljoin, urlsplit
import httpx
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

BASE = "https://books.toscrape.com/"
PAGES = [BASE] + [urljoin(BASE, f"catalogue/page-{i}.html") for i in range(2, 6)]

def safe(url):
    p = urlsplit(url)
    if p.scheme != "https" or p.netloc != "books.toscrape.com":
        raise ValueError(f"Unexpected origin: {url}")
    return url

def reference(client, url):
    response = client.get(safe(url))
    response.raise_for_status()
    soup = BeautifulSoup(response.content, "html.parser")
    return [{"title": a.select_one("h3 a")["title"],
             "price": a.select_one(".price_color").get_text(strip=True),
             "detail": safe(urljoin(url, a.select_one("h3 a")["href"]))}
            for a in soup.select("article.product_pod")]

def run():
    report = {"method": "deterministic_browser_baseline", "planned": 100,
              "rows": [], "reference_errors": []}
    with httpx.Client(timeout=20, follow_redirects=False) as client, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.route("**/*", lambda route: route.continue_() if
                   urlsplit(route.request.url).netloc == "books.toscrape.com" and
                   route.request.method == "GET" else route.abort())
        for url in PAGES:
            try:
                refs = reference(client, url)
                if len(refs) != 20:
                    raise ValueError(f"Expected 20 catalogue entries, observed {len(refs)}")
            except Exception as exc:
                report["reference_errors"].append({"url": url, "error": str(exc)[:300]})
                continue
            for index, expected in enumerate(refs):
                detail = index >= 10
                row = {"catalogue": url, "index": index,
                       "task": "detail" if detail else "listing", "expected": expected}
                start = time.monotonic()
                try:
                    page.goto(safe(url), wait_until="domcontentloaded", timeout=20000)
                    item = page.locator("article.product_pod").nth(index)
                    link = item.locator("h3 a")
                    title = link.get_attribute("title")
                    price = item.locator(".price_color").inner_text().strip()
                    source = page.url
                    if detail:
                        link.click(timeout=10000)
                        page.wait_for_load_state("domcontentloaded")
                        source = page.url
                        title = page.locator(".product_main h1").inner_text().strip()
                        price = page.locator(".product_main .price_color").inner_text().strip()
                    row.update(observed={"title": title, "price": price, "url": source},
                               passed=(title == expected["title"] and price == expected["price"]
                                       and source == (expected["detail"] if detail else url)))
                except Exception as exc:
                    row.update(passed=False, error=str(exc)[:300])
                row["seconds"] = round(time.monotonic()-start, 3)
                report["rows"].append(row)
                time.sleep(0.25)
        browser.close()
    report["executed"] = len(report["rows"])
    report["passed"] = sum(row["passed"] for row in report["rows"])
    report["not_executed"] = report["planned"] - report["executed"]
    return report

if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    raise SystemExit(0 if report["passed"] == report["planned"] else 1)
