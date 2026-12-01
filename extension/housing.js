// Read-only capture of public Gewobag listing cards, on the user's active tab.
export function captureHomes(){
  const stamp=new Date().toISOString();
  const fail=reason=>({version:1,kind:"homes",source:location.href,capturedAt:stamp,rows:[],reason});
  if(location.protocol!=="https:"||!["www.gewobag.de","gewobag.de"].includes(location.hostname)||!location.pathname.startsWith("/fuer-mietinteressentinnen/mietangebote/"))return fail("Open the Gewobag rental listings page first.");
  const clean=x=>(x||"").replace(/\s+/g," ").trim();
  const visible=e=>e instanceof HTMLElement&&e.getClientRects().length>0&&getComputedStyle(e).visibility==="visible"&&!e.closest("[hidden],[aria-hidden=true]");
  const links=[...document.querySelectorAll("a[href]")].filter(a=>visible(a)&&/Mietangebot ansehen/i.test(clean(a.innerText)));
  const rows=[],seen=new Set();let rejected=0;
  for(const a of links.slice(0,100)){
    let url;try{url=new URL(a.href);if(url.origin!==location.origin||url.username||url.password||url.protocol!=="https:")throw Error()}catch{rejected++;continue}
    if(seen.has(url.href))continue;
    let card=a.parentElement,match=null;
    for(let i=0;card&&i<12;i++,card=card.parentElement){
      const s=clean(card.innerText);
      const n=[...card.querySelectorAll("a[href]")].filter(x=>visible(x)&&/Mietangebot ansehen/i.test(clean(x.innerText))).length;
      if(n>1||s.length>3500)break;
      const title=[...card.querySelectorAll("h2,h3,h4")].filter(visible).map(x=>clean(x.innerText)).find(Boolean);
      const rent=s.match(/Gesamtmiete\s*(?:[|:]\s*)?(ab\s*)?([\d.]+,\d{2})\s*€/i);
      const rooms=s.match(/(\d+(?:[,.]\d+)?)\s*Zimmer/i);
      const area=s.match(/([\d.]+(?:,\d+)?)\s*m²/i);
      const address=s.match(/(?:^|\s)(\d{5}\s+Berlin(?:\/[^\s,|]+)?)/i);
      if(!title||!rent||!rooms)continue;
      const num=x=>Number(x.replace(/\./g,"").replace(",","."));
      const rentValue=num(rent[2]),roomValue=Number(rooms[1].replace(",","."));
      if(!Number.isFinite(rentValue)||rentValue<=0||!Number.isFinite(roomValue)||roomValue<=0)continue;
      // WBS badges in surrounding navigation are not evidence of this unit's eligibility.
      const eligibility=/ohne\s+WBS/i.test(title)?"no_wbs_explicit":/\bWBS\b|Wohnberechtigungsschein|Einkommensgrenze/i.test(title)?"restricted_or_check":"unknown";
      match={title:title.slice(0,220),url:url.href,location:address?.[1]||"Berlin (location not parsed)",rent:rentValue,rentMinimum:!!rent[1],rooms:roomValue,area:area?num(area[1]):null,eligibility,evidence:rent[0]+" | "+rooms[0]+(area?" | "+area[0]:"")};
      break;
    }
    if(match){seen.add(url.href);rows.push(match)}else rejected++;
  }
  return {version:1,kind:"homes",source:location.href,capturedAt:stamp,rows,rejected,observedLinks:links.length,reason:rows.length?"Captured visible cards. Confirm availability, rent and eligibility at the original listing.":"No reliably parseable visible listings. Use the provider's native filters."};
}
