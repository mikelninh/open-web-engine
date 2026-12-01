"""Bounded HTTP-only extraction, distinct from browser rendering."""
from urllib.parse import urljoin
import httpx
from bs4 import BeautifulSoup
from .engine import check_url

MAX_BYTES=2_000_000

def fetch_static(url, selectors=None):
    start=check_url(url)
    with httpx.Client(timeout=12,follow_redirects=False,trust_env=False) as client:
        for _ in range(5):
            check_url(url,start)
            with client.stream('GET',url,headers={'Accept':'text/html,application/xhtml+xml'}) as r:
                if r.is_redirect:
                    url=urljoin(url,r.headers['location']); continue
                r.raise_for_status()
                if 'html' not in r.headers.get('content-type','').lower(): raise ValueError('HTML required')
                raw=bytearray()
                for chunk in r.iter_bytes():
                    raw.extend(chunk)
                    if len(raw)>MAX_BYTES: raise ValueError('response too large')
                soup=BeautifulSoup(bytes(raw),'html.parser')
                title=soup.title.get_text(' ',strip=True) if soup.title else ''
                for tag in soup.select('script,style,noscript,template,[hidden]'): tag.decompose()
                fields={k:[e.get_text(' ',strip=True) for e in soup.select(s)][:100] for k,s in (selectors or {}).items()}
                root=soup.select_one('main,article') or soup.body or soup
                links=[{'text':a.get_text(' ',strip=True),'url':urljoin(url,a['href'])} for a in root.select('a[href]')[:100] if not a['href'].lower().startswith(('javascript:','data:'))]
                return {'url':url,'title':title,'text':root.get_text(' ',strip=True)[:50000],'fields':fields,'links':links,'mode':'static_http','rendered':False}
        raise ValueError('redirect limit exceeded')
