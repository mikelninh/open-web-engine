const API="https://www.arbeitnow.com/api/job-board-api";
const safeUrl=s=>{try{const u=new URL(s);return u.protocol==="https:"&&!u.username&&!u.password?u.href:null}catch{return null}};
const norm=s=>String(s??"").normalize("NFC").toLocaleLowerCase().trim();
const finite=n=>typeof n==="number"&&Number.isFinite(n)&&n>0;
const uniq=rows=>[...new Map(rows.map(r=>[r.url,r])).values()];
function parseHomes(data){
  if(!data||data.version!==1||data.kind!=="homes"||!Array.isArray(data.rows)||data.rows.length>100||!safeUrl(data.source)||!Number.isFinite(Date.parse(data.capturedAt)))throw Error("Invalid home capture.");
  const source=new URL(data.source);
  if(!["www.gewobag.de","gewobag.de"].includes(source.hostname)||!source.pathname.startsWith("/fuer-mietinteressentinnen/mietangebote/"))throw Error("Unsupported capture source.");
  return {...data,rows:uniq(data.rows.filter(r=>r&&safeUrl(r.url)&&new URL(r.url).origin===source.origin&&typeof r.title==="string"&&finite(r.rent)&&finite(r.rooms)).map(r=>({title:r.title.slice(0,220),url:safeUrl(r.url),location:String(r.location||"Berlin").slice(0,100),rent:r.rent,rentMinimum:r.rentMinimum!==false,rooms:r.rooms,area:finite(r.area)?r.area:null,eligibility:["no_wbs_explicit","restricted_or_check"].includes(r.eligibility)?r.eligibility:"unknown",evidence:String(r.evidence||"").slice(0,300)})))};
}
function filterHomes(rows,budget,rooms,area,hasWbs){
  return rows.filter(r=>r.rent<=budget&&r.rooms>=rooms&&(!area||norm(r.location+" "+r.title).includes(norm(area)))&&(hasWbs!=="no"||r.eligibility!=="restricted_or_check")).sort((a,b)=>a.rent-b.rent||b.rooms-a.rooms);
}
function jobRows(data){
  if(!data||!Array.isArray(data.data))throw Error("Unexpected job feed.");
  return uniq(data.data.slice(0,500).filter(r=>r&&typeof r.title==="string"&&safeUrl(r.url)).map(r=>({title:r.title.slice(0,220),company:String(r.company_name||"").slice(0,150),location:String(r.location||"").slice(0,150),remote:r.remote===true,tags:Array.isArray(r.tags)?r.tags.slice(0,15).map(String):[],url:safeUrl(r.url),created:Number.isFinite(r.created_at)?r.created_at:null})));
}
function filterJobs(rows,query,city,remote){
  const words=norm(query).split(/\s+/).filter(Boolean);
  return rows.filter(r=>(!city||norm(r.location).includes(norm(city))||(remote&&r.remote))&&words.every(w=>norm([r.title,r.company,...r.tags].join(" ")).includes(w))).sort((a,b)=>(b.created||0)-(a.created||0));
}
function compareRows(previous,current){
  const a=new Map(previous.map(x=>[x.url,x])),b=new Map(current.map(x=>[x.url,x]));
  return {added:current.filter(x=>!a.has(x.url)),removed:previous.filter(x=>!b.has(x.url)),changed:current.filter(x=>a.has(x.url)&&JSON.stringify(a.get(x.url))!==JSON.stringify(x))};
}

const $=id=>document.getElementById(id);
let homes=null,homeCurrent=null,jobCurrent=null;
const snapshotKey="openweb.scout.v1.";
function el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e}
function link(url,label){const a=el("a",label);a.href=safeUrl(url);a.target="_blank";a.rel="noopener noreferrer";return a}
function card(parent,row,label,description){const c=el("article",undefined,"result");if(label)c.append(el("span",label,"pill"));c.append(el("h3",row.title),el("p",description));if(safeUrl(row.url))c.append(link(row.url,"Open original listing ↗"));parent.append(c)}
function status(id,s){$(id).textContent=s}
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{document.querySelectorAll("[data-tab]").forEach(x=>x.setAttribute("aria-selected",String(x===b)));for(const k of ["home","jobs","watch"])$(k).hidden=k!==b.dataset.tab});
function homeCriteria(){const budget=Number($("budget").value),rooms=Number($("rooms").value);if(!finite(budget)||!finite(rooms))throw Error("Enter a positive budget and room count.");return {budget,rooms,area:$("area").value.trim(),wbs:$("wbs").value}}
function renderHomes(){try{const c=homeCriteria();const u=new URL("https://www.gewobag.de/fuer-mietinteressentinnen/mietangebote/");u.searchParams.set("objekttyp[]","wohnung");u.searchParams.set("zimmer_von",String(Math.floor(c.rooms)||1));$("source").href=u.href;const parent=$("homeresults");parent.replaceChildren();if(!homes){homeCurrent=null;return}const rows=filterHomes(homes.rows,c.budget,c.rooms,c.area,c.wbs);homeCurrent={criteria:JSON.stringify(c),source:homes.source,scope:"visible provider page",rows,at:homes.capturedAt}; $("savehome").disabled=!homes.rows.length;$("exporthome").disabled=false;status("homestatus",rows.length+" candidates from "+homes.rows.length+" captured cards · captured "+new Date(homes.capturedAt).toLocaleString()+". Recheck availability.");for(const r of rows)card(parent,r,"Check eligibility",new Intl.NumberFormat("de-DE",{style:"currency",currency:"EUR"}).format(r.rent)+(r.rentMinimum?" starting rent":" advertised rent")+" · "+r.rooms+" rooms · "+r.location+" · "+(r.eligibility==="restricted_or_check"?"WBS/income restriction mentioned":r.eligibility==="no_wbs_explicit"?"Title explicitly says no WBS":"WBS status unknown"));}catch(e){homeCurrent=null;$("savehome").disabled=true;status("homestatus",String(e.message||e))}}
$("homefilter").onclick=renderHomes;for(const id of ["budget","rooms","area","wbs"])$(id).addEventListener("change",renderHomes);
$("homefile").onchange=async()=>{try{const f=$("homefile").files[0];if(!f||f.size>500000)throw Error("Choose a capture JSON under 500 KB.");homes=parseHomes(JSON.parse(await f.text()));renderHomes()}catch(e){homes=null;homeCurrent=null;$("exporthome").disabled=true;$("homeresults").replaceChildren();$("savehome").disabled=true;status("homestatus",String(e.message||e))}finally{$("homefile").value=""}};
$("jobsearch").onclick=async()=>{const btn=$("jobsearch");btn.disabled=true;$("savejobs").disabled=true;jobCurrent=null;$("jobresults").replaceChildren();status("jobstatus","Fetching public job feed…");const criteria={query:$("query").value.trim(),city:$("city").value.trim(),remote:$("remote").checked};try{const res=await fetch(API,{credentials:"omit",signal:AbortSignal.timeout(15000),cache:"no-store"});if(!res.ok)throw Error("Job feed returned HTTP "+res.status);const rows=jobRows(await res.json());const hits=filterJobs(rows,criteria.query,criteria.city,criteria.remote);jobCurrent={criteria:JSON.stringify(criteria),source:API,scope:"first feed page",rows:hits,at:new Date().toISOString()};status("jobstatus",hits.length+" matches from "+rows.length+" feed records · fetched "+new Date(jobCurrent.at).toLocaleTimeString()+".");for(const r of hits.slice(0,100))card($("jobresults"),r,r.remote?"Remote marked by source":"Check work arrangement",r.company+" · "+r.location+(r.created?" · posted "+new Date(r.created*1000).toLocaleDateString():""));if(hits.length>100)status("jobstatus",hits.length+" matches; first 100 shown.");$("savejobs").disabled=false}catch(e){status("jobstatus","Feed unavailable. Open the original job board. "+String(e.message||e))}finally{btn.disabled=false}};
function save(kind,current){if(!current)return;try{localStorage.setItem(snapshotKey+kind,JSON.stringify(current));status(kind==="home"?"homestatus":"jobstatus","Saved this search locally. Refresh or capture again before comparing.")}catch{status(kind==="home"?"homestatus":"jobstatus","Local storage unavailable; nothing saved.")}}
$("savehome").onclick=()=>save("home",homeCurrent);$("savejobs").onclick=()=>save("jobs",jobCurrent);
function compare(kind,current){const parent=$("watchresults");parent.replaceChildren();try{const old=JSON.parse(localStorage.getItem(snapshotKey+kind)||"null");if(!old||!current)throw Error("Save a baseline, then re-run the same scout.");if(old.source!==current.source||old.scope!==current.scope||old.criteria!==current.criteria)throw Error("Use identical source, scope and search criteria.");if(Date.parse(current.at)<=Date.parse(old.at))throw Error("Capture or fetch a newer snapshot before comparing.");const d=compareRows(old.rows,current.rows);status("watchstatus",d.added.length+" newly observed · "+d.changed.length+" changed · "+d.removed.length+" no longer observed.");for(const [group,rows] of Object.entries(d))for(const r of rows.slice(0,50))card(parent,r,group==="removed"?"No longer observed":group==="added"?"Newly observed":"Changed",r.company||r.location||"Review source.");}catch(e){status("watchstatus",String(e.message||e))}}
$("comparehome").onclick=()=>compare("home",homeCurrent);$("comparejobs").onclick=()=>compare("jobs",jobCurrent);$("clear").onclick=()=>{try{localStorage.removeItem(snapshotKey+"home");localStorage.removeItem(snapshotKey+"jobs");$("watchresults").replaceChildren();status("watchstatus","Saved snapshots removed.")}catch{status("watchstatus","Storage unavailable.")}};
function download(name,data){const u=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
$("feedback").onclick=()=>{const outcome=$("pilotout").value;if(!outcome){status("feedbackstatus","Select your actual outcome first.");return}const mins=id=>$(id).value===""?null:Number($(id).value);download("openweb-pilot-feedback.json",{version:1,task:$("pilotkind").value,outcome,normalMinutes:mins("normal"),openwebMinutes:mins("actual")});status("feedbackstatus","Feedback exported. Share voluntarily with the project team.")};renderHomes();

(async()=>{try{const {homeCapture}=await chrome.storage.session.get("homeCapture");if(homeCapture){await chrome.storage.session.remove("homeCapture");homes=parseHomes(homeCapture);renderHomes();}}catch(e){status("homestatus","Capture could not be loaded: "+String(e.message||e))}})();

$("exporthome").onclick=()=>homes&&download("openweb-homes.json",homes);
