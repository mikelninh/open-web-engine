from fastapi import FastAPI
from fastapi.responses import HTMLResponse
app=FastAPI()
@app.get('/',response_class=HTMLResponse)
def home(): return '<html><title>Field Notes</title><body><h1>Field Notes</h1><a id="catalog" href="/catalog">Browse catalogue</a></body></html>'
@app.get('/catalog',response_class=HTMLResponse)
def catalog(): return '<html><title>Catalogue</title><body><h1>Catalogue</h1><button type="button" id="show" onclick="document.querySelector(\'#details\').hidden=false">Show details</button><section id="details" hidden><h2 id="proof">Available now</h2><p id="name">Ceramic teapot</p><p id="price">24 EUR</p></section></body></html>'
