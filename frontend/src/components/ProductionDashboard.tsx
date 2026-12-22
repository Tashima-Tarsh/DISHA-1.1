import { readinessLabel, recordPage } from "./researchStatus";
import { Component, lazy, Suspense, useState, useEffect, useRef, type ReactNode } from "react";
import { Activity, Database, LayoutDashboard, MapPin, Target, Trophy, Users, ClipboardList } from "lucide-react";
import { PlayerIntake, type IdentityCandidate } from "./PlayerIntake";
import { decodePool } from "./playerPool";
import { MatchCentre } from "./MatchCentre";
import "./MatchDesk.css";
import { parseExtractedReport } from "./extractMatchReport";
import { fixtureInputs, fixtureLink, recordDraft, snapshotId } from "./fixtureShare";
const Stadium = lazy(() => import("./StadiumWebGL").then(m=>({default:m.StadiumWebGL})));
class StadiumBoundary extends Component<{children: ReactNode}, {failed: boolean}> {
  state = {failed: false};
  static getDerivedStateFromError() { return {failed: true}; }
  render() { return this.state.failed ? <div role="status" className="p-4">3D stadium unavailable. Continue with match preparation and venue evidence.</div> : this.props.children; }
}
type Row=Record<string,unknown>;
type Props={request:(path:string,body?:unknown)=>Promise<Row>};
type Player={id:string;name:string;side:string;role:string;credits:number;ownership:number};
type Draft={evidenceText:string;weather:string;pitchType:string;paceWickets:string;spinWickets:string;venueMatches:string;firstAverage:string;secondAverage:string;venueAverage:string;teamAForm:string;teamBForm:string;id:string;date:string;competition:string;gender:string;format:string;teamA:string;teamB:string;venue:string;pitch:string;source:string;pool:string;xi:string[];batFirst:string;attested:boolean;history:Row[];venueHistory:Row[];teamAHistory:Row[];teamBHistory:Row[];analysis:Row|null;preToss:Row|null;glTail:Row|null;lineup:Row|null;budget:string;maxSide:string;captain:string;vice:string;rulesSource:string;roleBounds:string[];ownershipWeight:string;};
const empty=():Draft=>({evidenceText:"",weather:"",pitchType:"",paceWickets:"",spinWickets:"",venueMatches:"",firstAverage:"",secondAverage:"",venueAverage:"",teamAForm:"",teamBForm:"",id:"",date:"",competition:"",gender:"",format:"",teamA:"",teamB:"",venue:"",pitch:"",source:"",pool:"",xi:[],batFirst:"",attested:false,history:[],venueHistory:[],teamAHistory:[],teamBHistory:[],analysis:null,preToss:null,glTail:null,lineup:null,budget:"",maxSide:"",captain:"",vice:"",rulesSource:"",roleBounds:Array(8).fill(""),ownershipWeight:""});
const input="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-slate-100";
const button="desk-primary";
const secondary="desk-secondary";
const card="desk-panel space-y-4";
const str=(v:unknown)=>v===null||v===undefined?"Unavailable":String(v);
const obj=(v:unknown):Row=>v&&typeof v==="object"&&!Array.isArray(v)?v as Row:{};
const rows=(v:unknown):Row[]=>Array.isArray(v)?v.filter(x=>x&&typeof x==="object"&&!Array.isArray(x)) as Row[]:[];
const qs=(v:Record<string,string>)=>new URLSearchParams(v).toString();
const fmt=(v:unknown)=>typeof v==="number"&&Number.isFinite(v)?v.toFixed(2):str(v);
function parsePool(s:string):Player[]{
 const data=decodePool(s);if(data.length>100)throw new Error("Maximum 100 players.");
 const seen=new Set<string>();
 const out:Player[]=[];
 for(const original of data){
   const p=Object.fromEntries(Object.entries(original).map(([k,v])=>[k,v.trim()])) as typeof original;
   if(!p.id||!p.name||!["A","B"].includes(p.side)||!["WK","BAT","AR","BOWL"].includes(p.role))continue;
   if(!/^[A-Za-z0-9_-]{1,64}$/.test(p.id)||seen.has(p.id))throw new Error("Invalid or duplicate canonical player ID.");
   seen.add(p.id);
   const credits=p.credits===""?NaN:Number(p.credits),ownership=p.ownership===""?NaN:Number(p.ownership);
   if((p.credits!==""&&(!Number.isFinite(credits)||credits<=0||credits>50))||(p.ownership!==""&&(!Number.isFinite(ownership)||ownership<0||ownership>100)))throw new Error("Review player credit and ownership values.");
   out.push({id:p.id,name:p.name,side:p.side,role:p.role,credits,ownership});
 }
 return out;
}
function Table({data,columns}:{data:Row[];columns?:string[]}){
 const keys=columns||[...new Set(data.flatMap(Object.keys))];
 return data.length?<div className="max-h-[44rem] overflow-auto"><table className="w-full text-sm text-left"><thead className="sticky top-0 bg-slate-900 text-slate-400"><tr>{keys.map(k=><th key={k} className="p-2 whitespace-nowrap">{k.replaceAll("_"," ")}</th>)}</tr></thead><tbody>{data.map((r,i)=><tr key={i} className="border-t border-slate-800">{keys.map(k=><td key={k} className="p-2">{typeof r[k]==="object"&&r[k]!==null?JSON.stringify(r[k]):fmt(r[k])}</td>)}</tr>)}</tbody></table></div>:<p className="text-sm text-slate-400">No evidence returned.</p>;
}
const tabs=[{id:"studio",name:"Match Studio",Icon:LayoutDashboard},{id:"players",name:"Player Intelligence",Icon:Users},{id:"pitch",name:"3D Pitch & Venue",Icon:MapPin},{id:"gl",name:"GL Maker",Icon:Trophy},{id:"sl",name:"Small League Maker",Icon:Target},{id:"teams",name:"My Teams",Icon:Database},{id:"live",name:"Match Centre",Icon:Activity}];
const roles=["WK","BAT","AR","BOWL"];
async function loadHistorical(request:Props["request"],draft:Draft){
 const players=parsePool(draft.pool);
 if(!draft.date||!draft.gender||!draft.format||!players.length)return {history:[],venueHistory:[],teamAHistory:[],teamBHistory:[],warnings:[] as string[]};
 const scope={before:draft.date,gender:draft.gender,format:draft.format};
 const tasks=[
   request("history/match-preparation?"+qs({...scope,ids:players.map(p=>p.id).join(",")})),
   draft.venue?request("history/venue-dated?"+qs({...scope,name:draft.venue,limit:"30"})):Promise.resolve({rows:[]}),
   draft.teamA&&draft.format!=="T10"?request("history/team-form?"+qs({...scope,team:draft.teamA,limit:"5"})):Promise.resolve({rows:[]}),
   draft.teamB&&draft.format!=="T10"?request("history/team-form?"+qs({...scope,team:draft.teamB,limit:"5"})):Promise.resolve({rows:[]})
 ];
 const results=await Promise.allSettled(tasks);
 const values=results.map(r=>r.status==="fulfilled"?rows(r.value.rows):[]);
 return {history:values[0],venueHistory:values[1],teamAHistory:values[2],teamBHistory:values[3],warnings:results.flatMap((r,i)=>r.status==="rejected"?[["Player history","Venue history","Team A form","Team B form"][i]+" unavailable"]:[])};
}
export function ProductionDashboard({request}:Props){
 const [drafts,setDrafts]=useState<Draft[]>(()=>[empty()]);
  const [active,setActive]=useState(0),[tab,setTab]=useState("studio"),[busy,setBusy]=useState(true),[error,setError]=useState("");
 const [ready,setReady]=useState("Research readiness unchecked");
 const [savedLink,setSavedLink]=useState("");
 const snapshotRequest=useRef<Promise<Row>|null>(null);
 const [pageToken,setPageToken]=useState<string|null>(null);
 async function loadRecords(token=""){
   setSelected(null);
   if(!token){setSaved([]);setPageToken(null)}
   const page=recordPage(await request("model/records"+(token?"?"+qs({token}):"")));
   setSaved(old=>token?[...old,...page.items]:page.items);
   setPageToken(page.next)
 }
 const [detail,setDetail]=useState<Row[]>([]),[saved,setSaved]=useState<Row[]>([]),[selected,setSelected]=useState<Row|null>(null);
 const [dateFrom,setDateFrom]=useState(""),[dateTo,setDateTo]=useState(""),[archive,setArchive]=useState<Row[]>([]);

  const [workspaceStatus,setWorkspaceStatus]=useState("New public research match ready. Saved research records are public; do not enter private information.");
 const [deliveryMatch,setDeliveryMatch]=useState(""),[deliveryInnings,setDeliveryInnings]=useState("1"),[deliveryOver,setDeliveryOver]=useState(""),[deliveryRows,setDeliveryRows]=useState<Row[]>([]);
 const [feed,setFeed]=useState<Row>({}),[feedError,setFeedError]=useState("");
 const initialRequest=useRef(request);
 useEffect(()=>{
   let alive=true, inFlight=false;
   async function poll(){if(inFlight)return;inFlight=true;try{const result=await initialRequest.current("model/fixtures");if(alive){setFeed(result);setFeedError("");}}catch{if(alive)setFeedError("Fixture catalog unavailable.");}finally{inFlight=false;}}
   void poll();const timer=window.setInterval(()=>void poll(),60000);
   return()=>{alive=false;window.clearInterval(timer);};
 },[]);
  async function openFixture(m:Row){
    if(typeof m.id!=="string"||!Array.isArray(m.teams)||m.teams.length!==2)return;
    const existing=drafts.findIndex(x=>x.id===m.id);
    const s=(v:unknown)=>typeof v==="string"?v:"";
    const teamA=s(m.teams[0]),teamB=s(m.teams[1]);
    const format=["T20","IT20","ODI","T10"].includes(s(m.format))?s(m.format):"";
    const gender=["male","female"].includes(s(m.gender))?s(m.gender):"";
    const index=existing>=0?existing:drafts.length;
    const metadata={id:String(m.id),date:s(m.scheduled_date||m.start_utc).slice(0,10),competition:s(m.competition),format,gender,teamA,teamB,venue:s(m.venue),source:s(m.source_url||m.source)};
    setDrafts(old=>existing>=0?old.map((x,i)=>i===index?{...x,...metadata}:x):[...old,{...empty(),...metadata}]);
    setSavedLink("");setActive(index);setTab("studio");setWorkspaceStatus("Source fixture opened. Retrieving actual match evidence…");setError("");setDetail([]);setScreenshot("");
    try{
      if(typeof m.provider!=="string"||typeof m.provider_id!=="string")throw new Error("Provider fixture identity unavailable");
      const detail=await request("model/fixtures?"+qs({provider:m.provider,provider_id:m.provider_id}));
      const xi=obj(detail.playing_xi!==undefined?detail.playing_xi:m.playing_xi);
      const squads=obj(detail.squads!==undefined?detail.squads:m.squads);
      const toss=obj(detail.toss!==undefined?detail.toss:m.toss);
      const fullXI=rows(xi[teamA]).length===11&&rows(xi[teamB]).length===11;
      let unresolved=0;
      const sourceRows:Array<{id:string;name:string;side:string;role:string}>=[];
      for(const [side,team] of [["A",teamA],["B",teamB]] as const){
        for(const player of rows(fullXI?xi[team]:squads[team])){
          const id=s(player.canonical_id||player.registry_identifier);
          const name=s(player.name||player.longName);
          const roles=Array.isArray(player.roles)?player.roles.map(String):[];
          const reported=s(player.role);
          const role=["WK","BAT","AR","BOWL"].includes(reported)?reported:roles.some(x=>/wicketkeeper|wicket.keeper/i.test(x))?"WK":roles.some(x=>/all.?round/i.test(x))?"AR":roles.some(x=>/\bbowler\b/i.test(x))?"BOWL":roles.some(x=>/\bbatter\b|\bbatsman\b/i.test(x))?"BAT":"";
          if(!name||!role){unresolved++;continue;}
          if(!id)unresolved++;
          sourceRows.push({id,name,side,role});
        }
      }
      const ids=sourceRows.map(p=>p.id).filter(Boolean);
      const batFirst=toss.winner===teamA?(toss.decision==="bat"?"A":toss.decision==="bowl"?"B":""):toss.winner===teamB?(toss.decision==="bat"?"B":toss.decision==="bowl"?"A":""):"";
      const attested=fullXI&&sourceRows.length===22&&ids.length===22&&new Set(ids).size===22&&!!batFirst&&!m.stale&&m.detail_status==="SOURCE_RETRIEVED"&&detail.status==="SOURCE_RETRIEVED";
      const actualFormat=["T20","IT20","ODI","T10"].includes(s(detail.format))?s(detail.format):format;
      const actualGender=["male","female"].includes(s(detail.gender))?s(detail.gender):gender;
      setDrafts(old=>old.map((x,i)=>{
        if(i!==index)return x;
        if(!sourceRows.length)return {...x,format:actualFormat,gender:actualGender,attested:false};
        const saved=new Map<string,string[]>(x.pool.split("\n").map(line=>line.split("|")).filter(c=>c[0]).map(c=>[c[0],c] as [string,string[]]));
        const poolRows=sourceRows.map(p=>{
          const prev=p.id?saved.get(p.id):undefined;
          return [p.id,p.name,p.side,p.role,...(prev?prev.slice(4,10):["","","","","",""])].join("|");
        });
        return {...x,format:actualFormat,gender:actualGender,pool:poolRows.join("\n"),
          xi:fullXI?ids:[],batFirst,attested};
      }));
      setWorkspaceStatus(attested?"Source-reported playing XI, exact historical identities and correct toss decision populated. Fantasy platform credits and contest rules remain separate.":fullXI?"Source XI loaded; "+unresolved+" unresolved identity or role entries, or toss/freshness evidence missing.":sourceRows.length?"Actual pre-toss squad loaded. Reopen after toss to update confirmed XI.":"Actual fixture opened; source XI and squad unavailable.");
    }catch(e){setWorkspaceStatus("Fixture metadata opened; detail retrieval unavailable. "+(e instanceof Error?e.message:""));}
  }

  useEffect(()=>{
    let active=true;
    async function restore(){
      try{
        const id=snapshotId(window.location.search);
        if(!id)return;
        const response=await (snapshotRequest.current??=initialRequest.current("model/record?"+qs({id})));
        if(!active)return;
        const draft={...empty(),...recordDraft(response,id)};
        setDrafts([draft]);setActive(0);setTab("studio");
        setSavedLink(fixtureLink(window.location.href,id));
        setWorkspaceStatus("Saved caller-supplied fixture restored. Loading dated archive evidence…");
        const {warnings,...observed}=await loadHistorical(initialRequest.current,draft);
        if(!active)return;
        setDrafts([{...draft,...observed}]);setTab("players");
        setWorkspaceStatus(warnings.length?"Fixture restored; "+warnings.join("; "):"Fixture restored and dated archive evidence loaded. Toss and XI must be re-attested before final analysis.");
      }catch(e){if(active)setError(e instanceof Error?e.message:"Saved fixture unavailable.");}
      finally{if(active)setBusy(false);}
    }
    void restore();
    return()=>{active=false;};
  },[]);
 const d=drafts[active];
 const [screenshot,setScreenshot]=useState("");
 const modelSupported=["T20","IT20","ODI"].includes(d.format);
 let pool:Player[]=[];let poolError="";
 try{if(d.pool.trim())pool=parsePool(d.pool)}catch(e){poolError=e instanceof Error?e.message:"Invalid pool";}
 const xi=pool.filter(p=>d.xi.includes(p.id));
 const exactXI=xi.filter(p=>p.side==="A").length===11&&xi.filter(p=>p.side==="B").length===11&&xi.length===22;
 const complete=!!(d.id&&d.date&&d.competition&&d.gender&&d.format&&d.teamA&&d.teamB&&d.teamA!==d.teamB&&d.source);
 const analysisId=obj(d.analysis?.storage).record_id;
 const allRows=(()=>{try{return decodePool(d.pool)}catch{return []}})();
  const creditsReady=xi.length===22&&xi.every(p=>Number.isFinite(p.credits)&&Number.isFinite(p.ownership));
 async function resolveNames(names:string[]){setBusy(true);try{const out:Record<string,IdentityCandidate[]>={};for(let i=0;i<names.length;i+=10){const batch=names.slice(i,i+10);const r=await request("history/player-identities?"+qs({names:JSON.stringify(batch)}));for(const name of batch){const matches=rows(r.rows).filter(x=>x.requested_name===name);const byId=new Map<string,IdentityCandidate>();for(const x of matches){const c={id:String(x.player_id),name:String(x.player_name),exact:String(x.exact_match)==="true"};if(!byId.has(c.id)||c.exact)byId.set(c.id,c);}out[name]=[...byId.values()];}}return out;}finally{setBusy(false);}}
  function newMatch(){setSavedLink("");const id=crypto.randomUUID().replaceAll("-","");setDrafts(old=>[...old,{...empty(),id}]);setActive(drafts.length);setTab("studio");setDetail([]);setScreenshot("");setError("");setWorkspaceStatus("New independent match workspace.");}
 function patch(v:Partial<Draft>){setSavedLink("");setDrafts(old=>old.map((x,i)=>i===active?{...x,...v}:x))}
 function edit<K extends keyof Draft>(k:K,v:Draft[K]){patch({[k]:v,analysis:null,preToss:null,glTail:null,lineup:null,attested:false,...(k==="pool"?{xi:[],history:[]}:{}),...(["id","date","gender","format","competition","teamA","teamB"].includes(k)?{history:[],venueHistory:[],teamAHistory:[],teamBHistory:[]}:{}),...(k==="venue"?{venueHistory:[]}:{})})}
 function ruleEdit<K extends keyof Draft>(k:K,v:Draft[K]){patch({[k]:v,lineup:null})}
 async function run(f:()=>Promise<void>){setBusy(true);setError("");try{await f()}catch(e){setError(e instanceof Error?e.message:"Request failed")}finally{setBusy(false)}}

 function importReport(){const parsed=parseExtractedReport(d.evidenceText);patch({...parsed.fields,preToss:null,glTail:null,pool:parsed.pool,xi:[],batFirst:"",attested:false,analysis:null,lineup:null,history:[],venueHistory:[]});setWorkspaceStatus("Report imported. "+parsed.warnings.join(" "));}
 const scope=()=>({before:d.date,gender:d.gender,format:d.format});
 function requireFixture(){if(!complete)throw new Error("Complete the match details and evidence source first.");}
 async function saveFixture(){
   requireFixture();
   const saved=await request("model/fixture-snapshot",{draft:fixtureInputs(d),research_only:true});
   const link=fixtureLink(window.location.href,saved.record_id);
   if(saved.kind!=="fixture")throw new Error("Unexpected fixture save response.");
   setSavedLink(link);window.history.replaceState(null,"",link);
   setWorkspaceStatus("Public fixture snapshot saved. Open the link on any device; edits require a new save.");
 }
 async function importFixtureFile(file:File){
   if(file.size>100000)throw new Error("Fixture import exceeds 100 KB.");
   const draft=fixtureInputs(JSON.parse(await file.text()));
   patch({...empty(),...draft});setTab("studio");setWorkspaceStatus("Fixture file loaded. Save a public snapshot to obtain its shareable URL.");
 }
 async function preMatch(){requireFixture();const p=parsePool(d.pool);if(!p.length)throw new Error("Resolve player identities and roles first.");const {warnings,...history}=await loadHistorical(request,d);patch(history);setWorkspaceStatus(warnings.length?warnings.join("; "):"Historical evidence loaded.");setTab("players")}
 async function analyze(){requireFixture();if(!modelSupported)throw new Error("No validated delivery model for this format.");if(!exactXI||!d.batFirst||!d.attested)throw new Error("Exactly 11 confirmed players per side and confirmed batting-first evidence required.");
 const ordered=(side:string)=>xi.filter(p=>p.side===side).map(p=>({id:p.id,name:p.name,role:p.role}));
 const payload={research_only:true,competition:d.competition,model_candidate:"auto",simulations:30,allow_population_prior:false,fixture:{match_id:d.id.replace(/:/g,"-"),match_date:d.date,gender:d.gender,format:d.format,venue:d.venue||undefined,source:d.source,xi_confirmed:true,batting_first_confirmed:true,team_a:ordered(d.batFirst),team_b:ordered(d.batFirst==="A"?"B":"A")}};let r=await request("model/matchday",payload);
 for(let attempt=0;obj(r.specialist_runtime).status==="worker_pending"&&attempt<4;attempt++){setWorkspaceStatus("Trained model inference is running.");await new Promise(resolve=>setTimeout(resolve,2000));r=await request("model/matchday",payload)}
 if(obj(r.specialist_runtime).status==="worker_pending")throw new Error("Trained model worker still processing. Retry analysis.");patch({analysis:r,lineup:null});setWorkspaceStatus("Match analysis executed with "+(obj(r.specialist_runtime).applied?"trained specialist ensemble":String(obj(r.research_model_binding).id||"incumbent"))+" model."+(obj(r.specialist_runtime).status&&!obj(r.specialist_runtime).applied?" Specialist status: "+String(obj(r.specialist_runtime).status):""));setTab("players")}
  async function generate(mode:string){
    if(typeof analysisId!=="string"||!exactXI||!d.attested||!modelSupported)throw new Error("Run final match research first.");
    if(xi.length!==22||xi.some(p=>!Number.isFinite(p.credits)||!Number.isFinite(p.ownership)))throw new Error("Every confirmed player needs saved credits and ownership before GL optimization. Imported players are preserved; missing values are not replaced.");
 const values=[d.budget,d.maxSide,d.captain,d.vice,...d.roleBounds];if(values.some(x=>!x.trim()||!Number.isFinite(Number(x)))||!d.rulesSource.trim()||(mode==="GL"&&(!d.ownershipWeight.trim()||!Number.isFinite(Number(d.ownershipWeight)))))throw new Error("Enter all actual contest rules and the GL ownership weight.");
 const limits=Object.fromEntries(roles.map((r,i)=>[r,[Number(d.roleBounds[i*2]),Number(d.roleBounds[i*2+1])]]));
 const r=await request("model/lineup",{analysis_id:analysisId,mode,ownership_weight:mode==="GL"?Number(d.ownershipWeight):0,rules:{credit_budget:Number(d.budget),max_per_side:Number(d.maxSide),captain_multiplier:Number(d.captain),vice_multiplier:Number(d.vice),role_limits:limits,source:d.rulesSource},pool:xi.map(p=>({id:p.id,role:p.role,credits:p.credits,ownership:p.ownership,side:p.side===d.batFirst?"A":"B",source:d.source}))});patch({lineup:r});}
 const field=(label:string,key:"id"|"date"|"competition"|"teamA"|"teamB"|"venue"|"pitch"|"source"|"weather"|"pitchType"|"paceWickets"|"spinWickets"|"venueMatches"|"firstAverage"|"secondAverage"|"venueAverage"|"teamAForm"|"teamBForm",type="text")=><label>{label}<input className={input} type={type} value={d[key]} onChange={e=>edit(key,e.target.value)}/></label>;
 const resultPlayers=rows(d.analysis?.players).map(p=>({...p,team:p.side==="A"?(d.batFirst==="A"?d.teamA:d.teamB):(d.batFirst==="A"?d.teamB:d.teamA),p10:Array.isArray(p.quantiles)?p.quantiles[0]:null,median:Array.isArray(p.quantiles)?p.quantiles[1]:null,p90:Array.isArray(p.quantiles)?p.quantiles[2]:null}));
 function renderLineup(r:Row){return <div className="space-y-3"><div className="grid gap-2 sm:grid-cols-3">{[["Mode",r.mode],["Credits",r.credits],["Modeled partial points",r.modeled_partial_score_mean]].map(([k,v])=><div key={str(k)} className="rounded-lg bg-slate-950 p-3"><p className="text-xs text-slate-400">{str(k)}</p><p className="text-lg font-bold">{fmt(v)}</p></div>)}</div><Table data={rows(r.players).map(p=>({...p,designation:p.captain?"C":p.vice_captain?"VC":""}))} columns={["name","designation","role","credits","ownership","mean","p10","p90"]}/><p className="text-xs text-amber-300">{str(r.limitations)}</p><p className="text-xs text-slate-400 break-all">Saved record: {str(obj(r.storage).record_id)}</p></div>}
 return <section className="match-desk">
 <aside className="desk-sidebar"><div className="desk-brand"><span>DISHA</span><small>CRICKET OPERATIONS</small></div><div className="desk-nav-label">Workspaces</div><button type="button" disabled={busy} className="desk-primary" onClick={newMatch}>+ Create New Match</button>{drafts.map((x,i)=><button type="button" key={i} disabled={busy} onClick={()=>{setSavedLink("");setActive(i);setDetail([]);setError("");setWorkspaceStatus("");setScreenshot("");}} className={"desk-slot "+(i===active?"active":"")}><span className="desk-slot-number">0{i+1}</span><span><strong>{x.teamA&&x.teamB?x.teamA+" vs "+x.teamB:"New fixture"}</strong><small>{[x.date,x.format].filter(Boolean).join(" · ")||"New match"}</small></span></button>)}<div className="desk-nav-label">Analysis</div><nav>{tabs.map(({id,name,Icon})=><button type="button" key={id} disabled={busy} aria-current={tab===id?"page":undefined} onClick={()=>{setTab(id);setError("");}} className={"desk-nav "+(tab===id?"active":"")}><Icon size={17}/>{name}</button>)}</nav><div className="desk-sidebar-foot">Historical data archive<br/>Fixture source health in Match Records</div></aside>
 <div className="desk-main"><div className="desk-breadcrumb">Cricket / Match workspace / {tabs.find(x=>x.id===tab)?.name}</div>
  <header className="desk-match-head"><div><p className="desk-kicker">{[d.gender==="male"?"Men":d.gender==="female"?"Women":"",d.format,d.competition].filter(Boolean).join(" · ")||"Match preparation"}</p><h2>{d.teamA&&d.teamB?d.teamA+" vs "+d.teamB:"Prepare a match"}</h2><p className="desk-muted">{[d.date,d.venue].filter(Boolean).join(" · ")||"Enter the fixture and contest evidence to get started."}</p></div><div className="desk-actions"><span className="desk-muted">Public research workspace · no login required</span></div></header>
 <div className="desk-progress"><button onClick={()=>setTab("studio")}><span>01</span> Fixture <small>{complete?"Ready":"Pending"}</small></button><button onClick={()=>setTab("studio")}><span>02</span> Squad <small>{allRows.length} players</small></button><button onClick={()=>setTab("players")}><span>03</span> Pre-match <small>{d.history.length?"Loaded":"Pending"}</small></button><button onClick={()=>setTab("studio")}><span>04</span> Toss & XI <small>{exactXI&&d.attested?"Confirmed":"Pending"}</small></button><button onClick={()=>setTab("gl")}><span>05</span> Team <small>{d.lineup?"Generated":"Pending"}</small></button></div>
 <div className="desk-toolbar">
   <button disabled={busy} className={secondary} onClick={()=>void run(async()=>{
     setReady("Research readiness unverified");
     setReady(readinessLabel(await request("model/readiness")))
   })}>Check service</button>
   <button disabled={busy||!complete||!d.pool.trim()} className={button} onClick={()=>void run(saveFixture)}>Save public fixture & get link</button>
   <label className="desk-secondary inline-flex">Import saved fixture JSON<input hidden type="file" accept="application/json,.json" disabled={busy} onChange={e=>{const file=e.target.files?.[0];e.target.value="";if(file)void run(()=>importFixtureFile(file));}}/></label>
   <span role="status">{ready} · Research only · Contest rank probability uncalibrated</span>
 </div>
  <p className="desk-muted">Public fixture snapshots are visible to anyone with the link. Save only public match evidence, not private information. This does not save an attested XI or model forecast.</p>
 {savedLink&&<div className="desk-status"><a href={savedLink} target="_blank" rel="noopener noreferrer">Open saved fixture</a><input aria-label="Saved fixture URL" value={savedLink} readOnly className={input}/></div>}
 <div className="desk-status">{workspaceStatus||"Public research workspace ready. Saved research records are public; do not enter private information."}{d.format&&!modelSupported&&<span> · {d.format} historical evidence only; no validated prediction model.</span>}</div>
 {error&&<p role="alert" className="rounded-lg border border-rose-700 p-3 text-rose-300">{error}</p>}{busy&&<p role="status" className="text-emerald-300 text-sm">Processing actual evidence…</p>}
 <fieldset disabled={busy} className="space-y-4">
 {tab==="studio"&&<><div className={card}><h3 className="text-lg font-bold">01 · Register match</h3><div className="grid gap-3 sm:grid-cols-2">{field("Fixture ID","id")}{field("Match date","date","date")}{field("Competition","competition")}{field("Venue","venue")}{field("Team A","teamA")}{field("Team B","teamB")}<label>Gender<select className={input} value={d.gender} onChange={e=>edit("gender",e.target.value)}><option value="">Choose</option><option value="male">Men</option><option value="female">Women</option></select></label><label>Format<select className={input} value={d.format} onChange={e=>edit("format",e.target.value)}><option value="">Choose</option><option>ODI</option><option>T20</option><option>IT20</option><option>T10</option></select></label></div>{field("Fixture, roster and contest evidence source","source")}{field("Observed pitch notes (optional)","pitch")}</div><div className="desk-context"><div className={card}><h3>Venue & conditions</h3><div className="grid grid-cols-2 gap-3">{field("Pitch type","pitchType")}{field("Weather","weather")}{field("Venue sample matches","venueMatches","number")}{field("Average score","venueAverage","number")}{field("First innings average","firstAverage","number")}{field("Second innings average","secondAverage","number")}{field("Pace wickets","paceWickets","number")}{field("Spin wickets","spinWickets","number")}{field("Team A recent form","teamAForm")}{field("Team B recent form","teamBForm")}</div><p className="desk-muted">Contest evidence supplied by you, separate from archive statistics.</p></div><div className={card}><div className="desk-toolbar"><h3>Ground view</h3><button className="desk-secondary" onClick={()=>setTab("pitch")}>Venue analysis</button></div><div className="desk-ground"><StadiumBoundary><Suspense fallback={<p>Loading stadium…</p>}><Stadium className="w-full h-full" showHeatmap={false} venueName={d.venue||"Selected venue"}/></Suspense></StadiumBoundary></div><p className="desk-muted">Interactive WebGL schematic; not measured venue geometry.</p></div></div><div className={card}><h3 className="flex items-center gap-2"><ClipboardList size={18}/> Source evidence</h3><textarea className={input+" h-32"} aria-label="Original extracted evidence" value={d.evidenceText} onChange={e=>edit("evidenceText",e.target.value)} placeholder="Paste the complete screenshot extraction or source notes here."/><button type="button" className="desk-primary" disabled={!d.evidenceText.trim()} onClick={()=>void run(async()=>importReport())}>Import labeled match report</button><label className="desk-secondary inline-flex">Preview screenshot (local only)<input hidden type="file" accept="image/*" onChange={e=>{const file=e.target.files?.[0];if(!file)return;if(file.size>8000000){setError("Screenshot exceeds 8 MB");return;}const reader=new FileReader();reader.onload=()=>setScreenshot(String(reader.result));reader.readAsDataURL(file);}}/></label>{screenshot&&<img className="desk-screenshot" src={screenshot} alt="Supplied screenshot preview"/>}<p className="desk-muted">Screenshot preview is not OCR and is not uploaded. Paste extracted text to preserve it.</p></div>
 <div className={card}><h3>Player pool</h3><PlayerIntake key={active} value={d.pool} teamA={d.teamA} teamB={d.teamB} onChange={v=>edit("pool",v)} resolve={resolveNames}/>{poolError&&<p role="alert" className="text-rose-300">{poolError}</p>}<button className={button} disabled={!complete||!pool.length||!!poolError} onClick={()=>void run(preMatch)}>Run pre-match historical analysis ({pool.length} resolved players)</button></div>
 <div className={card}><h3 className="text-lg font-bold">03 · Toss and confirmed playing XI</h3><label>Batting-first side<select className={input} value={d.batFirst} onChange={e=>edit("batFirst",e.target.value)}><option value="">Pending toss</option><option value="A">{d.teamA||"Team A"}</option><option value="B">{d.teamB||"Team B"}</option></select></label><div className="grid gap-3 md:grid-cols-2">{["A","B"].map(side=><div key={side}><h4 className="font-semibold mb-2">{side==="A"?d.teamA||"Team A":d.teamB||"Team B"} · {xi.filter(p=>p.side===side).length}/11</h4>{pool.filter(p=>p.side===side).map(p=><label key={p.id} className="flex gap-2 items-center border-b border-slate-800 py-2 text-sm"><input type="checkbox" checked={d.xi.includes(p.id)} onChange={e=>edit("xi",e.target.checked?[...d.xi,p.id]:d.xi.filter(x=>x!==p.id))}/>{p.name}<span className="ml-auto text-slate-400">{p.role} · {Number.isFinite(p.credits)?p.credits:"—"} cr</span></label>)}</div>)}</div><label className="flex gap-2 items-start"><input type="checkbox" checked={d.attested} onChange={e=>patch({attested:e.target.checked,analysis:null,lineup:null})}/>I confirm the selected XIs and batting-first side using the supplied source.</label><button disabled={!complete||!exactXI||!d.batFirst||!d.attested||!modelSupported} className={button} onClick={()=>void run(analyze)}>Run final match analysis</button>{!modelSupported&&d.format&&<p className="desk-muted">Final prediction unavailable for {d.format}; historical analysis remains separate.</p>}</div></>}
 {tab==="players"&&<>{d.preToss&&<div className={card}><div className="desk-toolbar"><h3 className="text-lg font-bold">Computed pre-toss scenarios</h3><span className="desk-muted">AWS trained ODI model · conditional previous XI</span></div><p className="text-sm text-amber-300">Not a confirmed lineup or contest forecast. Partial scoring under the existing dated Dream11 profile; venue and fielding not modeled. All-prior refit; holdout metrics apply to the earlier evaluated fit.</p>{["A","B"].map(side=>{const scenario=obj(obj(d.preToss?.scenarios)[side]);return <div key={side}><h4 className="font-semibold">{side==="A"?d.teamA:d.teamB} batting first · {str(scenario.sample_count)} simulations</h4><Table data={rows(scenario.players)} columns={["name","mean","p10","median","p90","monte_carlo_se"]}/></div>})}<details><summary>Model provenance and joint covariance</summary><pre className="max-h-96 overflow-auto text-xs">{JSON.stringify(d.preToss,null,2)}</pre></details></div>}<div className={card}><div className="desk-toolbar"><h3 className="text-lg font-bold">Squad & pre-match intelligence</h3><button className={secondary} onClick={()=>setTab("studio")}>Edit match evidence</button></div><button className={button} disabled={!complete||!pool.length} onClick={()=>void run(preMatch)}>Refresh player pool analysis</button><Table data={allRows.map(p=>({...d.history.find(r=>r.player_id===p.id),name:p.name,team:p.side==="A"?d.teamA:d.teamB,role:p.role,credits:p.credits||null,selected_pct:p.ownership||null,captain_pct:p.captain||null,batting_positions:p.positions||null,previous_xi:p.lastMatch||null}))} columns={["name","team","role","credits","selected_pct","captain_pct","batting_positions","previous_xi","prior_matches","runs","batting_balls","bowling_balls","credited_wickets","last5_mean_runs","last5_mean_wickets","last5_sample","latest_date"]}/><p className="text-sm text-slate-400">{d.history.length} of {allRows.length} players have archive evidence. Historical aggregates strictly before the selected date; unavailable values are not zero.</p><div className="flex flex-wrap gap-2">{pool.map(p=><button key={p.id} className={secondary} onClick={()=>void run(async()=>{requireFixture();setDetail(rows((await request("history/player-history?"+qs({id:p.id,before:d.date,limit:"30"}))).rows))})}>{p.name}</button>)}</div>{detail.length>0&&<Table data={detail}/>}</div><div className={card}><h3>Venue and recent team records</h3><p className="desk-muted">Supplied snapshot: {d.teamAForm||"Unavailable"} / {d.teamBForm||"Unavailable"}. Archived results below are independent and may differ.</p><Table data={d.venueHistory}/><h4>{d.teamA||"Team A"} · archived form</h4><Table data={d.teamAHistory} columns={["match_date","teams","venue","winner"]}/><h4>{d.teamB||"Team B"} · archived form</h4><Table data={d.teamBHistory} columns={["match_date","teams","venue","winner"]}/></div><div className={card}><h3 className="text-lg font-bold">Post-toss player projections</h3>{d.analysis?<><Table data={resultPlayers} columns={["name","team","mean","p10","median","p90","variance"]}/><p className="text-xs text-amber-300">Partial delivery-based fantasy scores; fielding and full calibration unavailable. {str(d.analysis.n_sims)} joint scenarios.</p><details><summary>Model and opportunity evidence</summary><pre className="max-h-96 overflow-auto text-xs">{JSON.stringify(d.analysis,null,2)}</pre></details></>:<p>Run final match analysis after toss and XI confirmation in Match Studio.</p>}</div></>}
 {tab==="pitch"&&<div className={card}><h3 className="text-lg font-bold">Interactive 3D pitch & venue</h3><p className="text-sm text-slate-400">{d.venue||"Venue not entered"} · generic schematic stadium, not surveyed geometry. No measured ball tracking connected.</p><div className="h-[460px] overflow-hidden rounded-xl"><StadiumBoundary><Suspense fallback={<p>Loading WebGL stadium…</p>}><Stadium className="w-full h-full" showHeatmap={false} venueName={d.venue||"Selected venue"}/></Suspense></StadiumBoundary></div><p>{d.pitch||"No observed pitch notes supplied."}</p><button className={button} disabled={!d.venue||!complete} onClick={()=>void run(async()=>patch({venueHistory:rows((await request("history/venue-dated?"+qs({...scope(),name:d.venue,limit:"30"}))).rows)}))}>Load historical venue record</button><Table data={d.venueHistory}/><p className="text-xs text-slate-400">Observed venue innings strictly before the fixture date; not a calibrated pitch prediction.</p></div>}
 {tab==="gl"&&<div className={card}><div className="desk-toolbar"><h3 className="text-lg font-bold">Grand League Maker · joint tail objective</h3><span className="desk-muted">Top 0.1% of modeled field</span></div><p className="text-sm text-slate-300">Automatically uses the saved player credits, roles, selection and captain percentages. No manual ownership penalty. Selects one lineup and C/VC jointly from aligned match scenarios.</p><div className="grid gap-2 sm:grid-cols-3">{[["Players with saved credits",pool.filter(p=>Number.isFinite(p.credits)).length],["Previous-XI scenarios",d.preToss?Object.values(obj(d.preToss.scenarios)).map(x=>str(obj(x).sample_count)).join(" + "):"Unavailable"],["Current XI / toss",exactXI&&d.attested&&d.batFirst?"Caller confirmed":"Pending"]].map(([k,v])=><div key={str(k)} className="rounded-lg bg-slate-950 p-3"><p className="text-xs text-slate-400">{str(k)}</p><p className="text-lg font-bold">{str(v)}</p></div>)}</div><p className="text-sm text-amber-300">DREM contest rules, fielding calibration and actual competing entries are not verified. A reference-rule result is research, not a contest-valid final team.</p><button className={secondary} onClick={()=>void run(async()=>{const r=await request("model/records");setWorkspaceStatus("Public research records loaded: "+String(rows(r.records).length));})}>Refresh public research records</button>{d.glTail?<><h4 className="font-semibold">Computed conditional results · not confirmed XI</h4>{d.glTail.status==="CONDITIONAL_CONTEST_TAIL_RESEARCH"?<><p className="text-sm text-slate-300">Venue-adjusted delivery model. Role minimum: one per role. Side caps 7 and 10 are sensitivity scenarios, not verified DREM constraints. New bowling-spell model not included in this saved run.</p>{rows(d.glTail.contest_results).map((r,i)=><details key={i} open={i<2}><summary className="font-semibold">₹{str(r.fee)} GL · {str(r.capacity)} spots · top {str(r.target_rank)} · side cap {str(r.side_cap_sensitivity)}</summary><p>Credits: {fmt(r.credits)} · candidate configurations evaluated: {str(r.candidate_configurations_evaluated)}</p><Table data={rows(r.players).map(p=>({...p,designation:p.captain?"C":p.vice_captain?"VC":""}))} columns={["name","designation","role","credits"]}/><Table data={Object.entries(obj(r.holdout)).map(([condition,v])=>({condition,...obj(v)}))} columns={["condition","scenarios","strict_hits","modeled_rate","mean_partial_score"]}/></details>)}</>:<><p>Credits used: {fmt(d.glTail.credits)} · solver gap: {fmt(d.glTail.solver_gap)}</p><Table data={rows(d.glTail.players).map(p=>({...p,designation:p.captain?"C":p.vice_captain?"VC":""}))} columns={["name","designation","role","credits"]}/></>}<details><summary>Evidence and limitations</summary><pre className="max-h-96 overflow-auto text-xs">{JSON.stringify(d.glTail,null,2)}</pre></details></>:<p className="desk-muted">No completed matching tail research result is available yet.</p>}</div>}{tab==="sl"&&<div className={card}><h3 className="text-lg font-bold">Small League Maker</h3><p className="text-sm text-slate-400">Expected partial points and downside-aware objective. Uses saved final analysis, not generic predictions.</p>{!analysisId&&<p className="text-amber-300 text-sm">Final match analysis required.</p>}<div className="grid gap-3 sm:grid-cols-2">{([["Credit budget","budget"],["Max players per side","maxSide"],["Captain multiplier","captain"],["Vice-captain multiplier","vice"]] as const).map(([label,key])=><label key={key}>{label}<input className={input} type="number" step="any" value={d[key]} onChange={e=>ruleEdit(key,e.target.value)}/></label>)}</div><label>Contest rule source<input className={input} value={d.rulesSource} onChange={e=>ruleEdit("rulesSource",e.target.value)}/></label><div className="grid gap-2 sm:grid-cols-4">{roles.map((role,i)=><div key={role}><p>{role}</p><label className="text-xs">Minimum<input type="number" className={input} value={d.roleBounds[2*i]} onChange={e=>ruleEdit("roleBounds",d.roleBounds.map((v,j)=>j===2*i?e.target.value:v))}/></label><label className="text-xs">Maximum<input type="number" className={input} value={d.roleBounds[2*i+1]} onChange={e=>ruleEdit("roleBounds",d.roleBounds.map((v,j)=>j===2*i+1?e.target.value:v))}/></label></div>)}</div><button className={button} disabled={!analysisId||!creditsReady||!modelSupported} onClick={()=>void run(()=>generate("SL"))}>Generate and save one SL team</button>{d.lineup&&d.lineup.mode==="SL"&&renderLineup(d.lineup)}</div>}
  {tab==="teams"&&<div className={card}><h3 className="text-lg font-bold">My Teams & public research records</h3><button disabled={busy} className={button} onClick={()=>void run(()=>loadRecords())}>Load public research records</button>
 <p role="status">{pageToken===null?"Load your saved teams and research.":saved.length?saved.length+" records loaded":"No saved records on this page."}</p>
 {pageToken&&<button disabled={busy} className={secondary} onClick={()=>void run(()=>loadRecords(pageToken))}>Load more</button>}{saved.map(r=><button key={str(r.record_id)} className="block w-full text-left border-b border-slate-800 py-2 text-sm break-all" disabled={busy} onClick={()=>void run(async()=>{
 setSelected(null);
 const record=await request("model/record?"+qs({id:str(r.record_id)}));
 if(record.record_id!==r.record_id)throw Error("Record identity mismatch");
 setSelected(record)
 })}>{str(r.record_id)} · {str(r.last_modified)}</button>)}{selected&&<><p>{str(selected.kind)} · {str(selected.match_id)}</p>{selected.kind==="team"?renderLineup({...obj(selected.report),storage:{record_id:selected.record_id}}):<><p>Research only · Model {str(obj(selected.report).model_key)} · Cutoff {str(obj(selected.report).forecast_cutoff)} · Simulations {str(obj(obj(selected.report).simulation).count)}</p>
 {rows(obj(selected.report).players).map(p=><p key={str(p.id)}>{str(p.name)} · Mean points {str(p.mean)} · Monte Carlo standard error {str(p.mcse)}</p>)}
 <details><summary>Stored research evidence</summary><pre className="max-h-96 overflow-auto text-xs">{JSON.stringify(selected,null,2)}</pre></details></>}</>}</div>}
  {tab==="live"&&<MatchCentre feed={feed} error={feedError} busy={busy} onOpen={openFixture}/>}
  </fieldset><div className={card}><h3 className="text-lg font-bold">Historical archive & deliveries</h3><div className="grid gap-3 sm:grid-cols-2"><label>From<input type="date" className={input} value={dateFrom} onChange={e=>setDateFrom(e.target.value)}/></label><label>To<input type="date" className={input} value={dateTo} onChange={e=>setDateTo(e.target.value)}/></label></div><button className={button} disabled={!dateFrom||!dateTo||dateFrom>dateTo} onClick={()=>void run(async()=>setArchive(rows((await request("history/matches?"+qs({from:dateFrom,to:dateTo,limit:"100"}))).rows)))}>Find recorded matches</button><Table data={archive} columns={["match_id","match_date","teams","venue","winner","toss_winner","toss_decision"]}/><h4 className="font-semibold">Actual ball-by-ball record</h4><div className="grid sm:grid-cols-3 gap-2"><label>Archived match ID<input className={input} value={deliveryMatch} onChange={e=>{setDeliveryMatch(e.target.value);setDeliveryRows([])}}/></label><label>Innings<select className={input} value={deliveryInnings} onChange={e=>{setDeliveryInnings(e.target.value);setDeliveryRows([])}}><option>1</option><option>2</option></select></label><label>Over (0–49)<input className={input} type="number" min="0" max="49" value={deliveryOver} onChange={e=>{setDeliveryOver(e.target.value);setDeliveryRows([])}}/></label></div><button className={button} disabled={!deliveryMatch||!deliveryOver} onClick={()=>void run(async()=>setDeliveryRows(rows((await request("history/deliveries?"+qs({match_id:deliveryMatch,innings:deliveryInnings,over:deliveryOver,limit:"100"}))).rows)))}>Load observed deliveries</button><Table data={deliveryRows}/></div></div></section>;
}
