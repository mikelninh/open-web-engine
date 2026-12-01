import {extract,csv,validateRecipe} from "./core.js";
const $=id=>document.getElementById(id);
let current=null, busy=false;
const storage=chrome.storage.local;
function status(s){$("status").textContent=s}
function download(name,data,type){const u=URL.createObjectURL(new Blob([data],{type}));const a=document.createElement("a");a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
async function tab(){const [t]=await chrome.tabs.query({active:true,currentWindow:true});if(!t?.id||!/^https?:\/\//.test(t.url||""))throw Error("Open an ordinary HTTP(S) page.");return t}
function display(r,kind,t){
  current={rows:r.rows,kind,url:new URL(t.url).origin+new URL(t.url).pathname,tabId:t.id};
  $("result").textContent=JSON.stringify(r.rows,null,2);$("count").textContent=r.rows.length+" rows";
  status([r.rows.length?"Extracted visible page data.":"No matching rows.",r.note,r.truncated?"Limited to 250 rows.":""].filter(Boolean).join(" "));
  for(const id of ["csv","copy","baseline","compare"])$(id).disabled=!r.rows.length;
  $("share").disabled=!validateRecipe({version:1,kind});
}
async function run(kind){
  if(busy)return;busy=true;status("Reading current tab…");
  try{
    const t=await tab();let selector="";
    if(kind==="field"){const {field}=await storage.get("field");const u=new URL(t.url);if(!field||field.origin!==u.origin||field.path!==u.pathname)throw Error("Open the same page path where the field was taught.");selector=field.selector}
    const [{result:r}]=await chrome.scripting.executeScript({target:{tabId:t.id},func:extract,args:[kind,selector]});
    if(!r)throw Error("No page result.");
    if(kind==="teach"&&r.selector){await storage.set({field:{selector:r.selector,origin:r.origin,path:r.path}});await refresh()}
    display(r,kind==="teach"?"field":kind,t);
  }catch(e){current=null;$("result").textContent="";$("count").textContent="0 rows";for(const id of ["csv","copy","baseline","compare","share"])$(id).disabled=true;status(String(e.message||e))}finally{busy=false}
}
async function refresh(){const {field}=await storage.get("field");$("memory").textContent=field?"Saved locally for "+field.origin+field.path:"No saved field.";$("replay").disabled=!field}
document.querySelectorAll("[data-kind]").forEach(b=>b.onclick=()=>run(b.dataset.kind));
$("teach").onclick=()=>run("teach");$("replay").onclick=()=>run("field");$("forget").onclick=async()=>{await storage.remove(["field","baseline"]);await refresh();status("Private field and comparison baseline removed.")};
$("csv").onclick=()=>current&&download("openweb-results.csv",csv(current.rows),"text/csv;charset=utf-8");
$("copy").onclick=async()=>{try{await navigator.clipboard.writeText(JSON.stringify(current.rows,null,2));status("Copied.")}catch{status("Clipboard blocked; use CSV.")}};
$("baseline").onclick=async()=>{if(current){await storage.set({baseline:{kind:current.kind,url:current.url,rows:current.rows}});status("Baseline saved only on this device. No scheduling.")}};
$("compare").onclick=async()=>{if(!current)return;const {baseline}=await storage.get("baseline");if(!baseline||baseline.kind!==current.kind||baseline.url!==current.url){status("No matching baseline. Use Remember first.");return}status(JSON.stringify(baseline.rows)===JSON.stringify(current.rows)?"No change from saved extraction.":"Extraction changed; review both snapshots.");$("result").textContent=JSON.stringify({previous:baseline.rows,current:current.rows},null,2)};
$("share").onclick=()=>{const r={version:1,kind:current?.kind};if(validateRecipe(r))download("openweb-recipe.json",JSON.stringify(r,null,2),"application/json")};
$("import").onchange=async()=>{try{const f=$("import").files[0];if(!f||f.size>1024)throw Error("Recipe too large.");const r=JSON.parse(await f.text());if(!validateRecipe(r))throw Error("Unsupported recipe. Only built-in IDs are accepted.");status("Recipe accepted. Running on current tab.");await run(r.kind)}catch(e){status(String(e.message||e))}finally{$("import").value=""}};
$("feedback").onclick=()=>{if(!$("useful").value||!$("pay").value){status("Choose both pilot answers first.");return}download("openweb-pilot.json",JSON.stringify({version:1,useful:$("useful").value,cloudPriceInterest:$("pay").value},null,2),"application/json");status("Feedback exported. Share voluntarily with the project team.")};
refresh();

import {captureHomes} from "./housing.js";
$("homes").onclick=async()=>{if(busy)return;busy=true;$("homes").disabled=true;try{const t=await tab();const [{result:r}]=await chrome.scripting.executeScript({target:{tabId:t.id},func:captureHomes});if(!r?.rows?.length){status(r?.reason||"No listings captured.");return}await chrome.storage.session.set({homeCapture:r});await chrome.tabs.create({url:chrome.runtime.getURL("scout.html")});status(r.rows.length+" home candidates captured. "+r.rejected+" cards could not be parsed.");}catch(e){status(String(e.message||e))}finally{busy=false;$("homes").disabled=false}};

$("scouts").onclick=()=>chrome.tabs.create({url:chrome.runtime.getURL("scout.html")});
