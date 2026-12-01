// Self-contained function injected only into the user-authorised active tab.
export function extract(kind, selector="") {
  const clean=s=>(s||"").replace(/\s+/g," ").trim().slice(0,2000);
  const visible=e=>e instanceof HTMLElement && e.getClientRects().length>0 && getComputedStyle(e).visibility==="visible" && !e.closest("[hidden],[aria-hidden=true],input,textarea,select,script,style");
  const text=e=>visible(e)?clean(e.innerText):"";
  const safeURL=s=>{try{const u=new URL(s,location.href);return ["https:","http:"].includes(u.protocol)&&!u.username&&!u.password?u.href:""}catch{return ""}};
  const root=document.querySelector("main,article")||document.body;
  let rows=[],note="";
  if(kind==="links"){
    rows=[...root.querySelectorAll("a[href]")].filter(visible).map(a=>({title:text(a),url:safeURL(a.href)})).filter(x=>x.title&&x.url);
    const seen=new Set();rows=rows.filter(x=>{const key=x.url+"\n"+x.title;if(seen.has(key))return false;seen.add(key);return true});
  }else if(kind==="tables"){
    for(const [i,t] of [...root.querySelectorAll("table")].entries()){
      if(!visible(t))continue;
      for(const [j,r] of [...t.rows].entries()){
        if(!visible(r))continue;
        rows.push({table:i+1,row:j+1,cells:[...r.cells].map(text).join(" | ")});
      }
    }
  }else if(kind==="prices"){
    const re=/(?:[€£$]\s*\d[\d.,]*|\d[\d.,]*\s*(?:€|EUR|GBP|USD))/g;
    // Smallest visible text blocks with an explicit currency; never infer a product match.
    for(const e of root.querySelectorAll("p,span,li,td,div")){
      if(!visible(e)||[...e.children].some(c=>visible(c)&&text(c).match(re)))continue;
      const s=text(e);if(s.length>240)continue;
      for(const amount of s.match(re)||[])rows.push({price:amount,context:s});
    }
    note="Visible currency strings, not verified product offers or total prices.";
  }else if(kind==="outline"){
    rows=[...root.querySelectorAll("h1,h2,h3,h4,h5,h6")].filter(visible).map(e=>({level:e.tagName,title:text(e)})).filter(x=>x.title);
  }else if(kind==="teach"){
    const sel=getSelection(),anchor=sel?.anchorNode;
    if(!sel||sel.isCollapsed||!anchor)return {rows:[],note:"Highlight a short piece of page text first."};
    let el=anchor.nodeType===1?anchor:anchor.parentElement;
    if(!visible(el)||!el.contains(sel.focusNode)||el.closest("[contenteditable],form"))return {rows:[],note:"Select text inside one ordinary page element."};
    let parts=[],node=el;
    while(node&&node!==document.body&&parts.length<12){
      const tag=node.tagName.toLowerCase(),siblings=[...node.parentElement.children].filter(x=>x.tagName===node.tagName);
      parts.unshift(tag+":nth-of-type("+(siblings.indexOf(node)+1)+")");node=node.parentElement;
    }
    if(node!==document.body)return {rows:[],note:"Element is too deeply nested."};
    const css="body > "+parts.join(" > ");
    if(document.querySelectorAll(css).length!==1)return {rows:[],note:"Cannot uniquely identify this element."};
    return {rows:[{text:text(el)}],selector:css,origin:location.origin,path:location.pathname,note:"Positional selector; review every replay. Layout changes may select a different element."};
  }else if(kind==="field"){
    // Only the restricted selector grammar produced by teach, no arbitrary execution.
    if(selector.length>500||!/^body(?: > [a-z][a-z0-9-]*:nth-of-type\([1-9]\d{0,3}\)){1,12}$/.test(selector))return {rows:[],note:"Invalid skill selector."};
    const els=document.querySelectorAll(selector);
    if(els.length===1&&visible(els[0])&&!els[0].closest("[contenteditable],form"))rows=[{text:text(els[0])}];
    note="Review the current field; structural match is not semantic verification.";
  }else return {rows:[],note:"Unknown skill."};
  return {rows:rows.slice(0,250),note,source:location.origin+location.pathname,truncated:rows.length>250};
}
export function csv(rows){
  if(!rows.length)return "";
  const keys=[...new Set(rows.flatMap(r=>Object.keys(r)))];
  const cell=v=>{let s=String(v??"");if(/^\s*[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
  return [keys.map(cell).join(","),...rows.map(r=>keys.map(k=>cell(r[k])).join(","))].join("\r\n");
}
export function validateRecipe(r){
  return !!r&&r.version===1&&["links","tables","prices","outline"].includes(r.kind)&&Object.keys(r).every(k=>["version","kind"].includes(k));
}
