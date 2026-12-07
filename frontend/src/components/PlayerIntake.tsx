import { useState } from "react";
import { Plus, Trash2, Upload, Search, FileText } from "lucide-react";

export type PoolRow={id:string;name:string;side:string;role:string;credits:string;ownership:string;captain:string;vice:string;positions:string;lastMatch:string};
const keys=["id","name","side","role","credits","ownership","captain","vice","positions","lastMatch"] as const;
const blank=(side="A"):PoolRow=>({id:"",name:"",side,role:"",credits:"",ownership:"",captain:"",vice:"",positions:"",lastMatch:""});
export function decodePool(text:string):PoolRow[]{
 return text.split(/\r?\n/).filter(x=>x.trim()).map(line=>{
  const parts=line.includes(" | ")?line.split(" | "):line.split("|");if(parts.length!==6&&parts.length!==10)throw new Error("Each player needs 6 or 10 pipe-separated fields.");
  return Object.fromEntries(keys.map((k,i)=>[k,parts[i]??""])) as PoolRow;
 });
}
export function encodePool(rows:PoolRow[]):string{
 return rows.map(row=>keys.map(k=>row[k].replace(/[|\r\n]/g," ")).join(" | ")).join("\n");
}
function csvCells(line:string):string[]{
 const result:string[]=[];let cell="",quoted=false;
 for(let i=0;i<line.length;i++){const c=line[i];if(c==='"'){if(quoted&&line[i+1]==='"'){cell+='"';i++;}else quoted=!quoted;}else if(c===','&&!quoted){result.push(cell.trim());cell="";}else cell+=c;}
 if(quoted)throw new Error("Unclosed CSV quotation");result.push(cell.trim());return result;
}
const aliases:Record<string,string[]>={id:["id","player_id","canonical_id"],name:["name","player","player_name"],side:["side","team"],role:["role"],credits:["credits","credit"],ownership:["ownership","selected","selected_pct","sel_pct"],captain:["captain","captain_pct","c_pct"],vice:["vice","vice_pct","vc_pct"],positions:["positions","batting_order","batting_positions"],lastMatch:["lastmatch","last_match","played_last_match"]};
const norm=(v:string)=>v.toLowerCase().trim().replace(/%/g," pct").replace(/[^a-z0-9]+/g,"_").replace(/^_|_$/g,"");
export function importPool(text:string,teamA:string,teamB:string):PoolRow[]{
 let raw:Record<string,unknown>[];
 if(text.trim().startsWith("[")||text.trim().startsWith("{")){
   const data=JSON.parse(text);raw=Array.isArray(data)?data:data.players;
   if(!Array.isArray(raw))throw new Error("JSON requires a players array.");
 }else{
   const lines=text.split(/\r?\n/).map(v=>v.trim()).filter(Boolean);
   if(lines.length<2)throw new Error("Include a header and player rows.");
   const delim=lines[0].includes("\t")?"\t":lines[0].includes("|")?"|":",";
   const cells=(l:string)=>delim===","?csvCells(l):l.replace(/^\||\|$/g,"").split(delim).map(v=>v.trim());
   const header=cells(lines[0]).map(norm);
   raw=lines.slice(1).filter(l=>!/^[-:|\s]+$/.test(l)).map(l=>Object.fromEntries(cells(l).map((v,i)=>[header[i],v])));
 }
 if(!raw.length||raw.length>50)throw new Error("Import 1–50 players.");
 return raw.map((item,i)=>{
   if(!item||typeof item!=="object")throw new Error("Invalid player "+(i+1));
   const obj=Object.fromEntries(Object.entries(item).map(([k,v])=>[norm(k),v]));
   const row=blank("");
   for(const k of keys){const v=aliases[k].map(a=>obj[a]).find(x=>x!==undefined&&x!==null);row[k]=v===undefined?"":Array.isArray(v)?v.join(", "):String(v).trim();}
   const s=row.side.toLowerCase();row.side=s==="a"||s==="team a"||(teamA&&s===teamA.toLowerCase())?"A":s==="b"||s==="team b"||(teamB&&s===teamB.toLowerCase())?"B":"";
   row.role=row.role.toUpperCase();row.lastMatch=/^(yes|true|1|played)$/i.test(row.lastMatch)?"yes":/^(no|false|0)$/i.test(row.lastMatch)?"no":"";
   for(const k of ["credits","ownership","captain","vice"] as const){row[k]=row[k].replace(/%$/,"").trim();if(/^(?:-|—|n\/a|not visible|unavailable|null)$/i.test(row[k]))row[k]="";}
   if(!row.name)throw new Error("Missing player name on row "+(i+1));
   return row;
 });
}
export type IdentityCandidate={id:string;name:string;exact:boolean};
type Props={value:string;onChange:(value:string)=>void;teamA:string;teamB:string;resolve:(names:string[])=>Promise<Record<string,IdentityCandidate[]>>};
export function PlayerIntake({value,onChange,teamA,teamB,resolve}:Props){
 const [source,setSource]=useState(""),[notice,setNotice]=useState(""),[busy,setBusy]=useState(false),[showImport,setShowImport]=useState(false),[candidates,setCandidates]=useState<Record<string,IdentityCandidate[]>>({});
 let data:PoolRow[]=[];try{data=decodePool(value);}catch{ /* legacy malformed input can be replaced by import */ }
 const update=(i:number,k:keyof PoolRow,v:string)=>onChange(encodePool(data.map((r,j)=>j===i?{...r,[k]:v}:r)));
 function apply(text:string){try{const parsed=importPool(text,teamA,teamB);onChange(encodePool(parsed));setNotice("Imported "+parsed.length+" players. Review missing fields and resolve names.");setShowImport(false);}catch(e){setNotice(e instanceof Error?e.message:"Import failed");}}
 async function resolveAll(){setBusy(true);setNotice("");try{const unresolved=data.filter(p=>!p.id&&p.name);const matches=await resolve([...new Set(unresolved.map(p=>p.name))]);setCandidates(matches);const next=data.map(p=>{const exact=matches[p.name]?.filter(c=>c.exact)??[];return !p.id&&exact.length===1?{...p,id:exact[0].id}:p;});onChange(encodePool(next));setNotice(next.filter(p=>p.id).length+" of "+next.length+" identities resolved. Select an archive candidate for abbreviated or ambiguous names.");}catch(e){setNotice(e instanceof Error?e.message:"Lookup failed");}finally{setBusy(false);}}
 return <div className="desk-intake">
 <div className="desk-toolbar"><div><strong>{data.length} players</strong><span className="desk-muted"> · {data.filter(p=>p.id).length} IDs resolved · {data.filter(p=>p.credits!=="").length} credit values</span></div><div className="desk-actions"><button type="button" className="desk-secondary" disabled={busy} onClick={()=>setShowImport(!showImport)}><Upload size={15}/>Import data</button><button type="button" className="desk-secondary" disabled={busy||!data.some(p=>p.name&&!p.id)} onClick={()=>void resolveAll()}><Search size={15}/>{busy?"Resolving…":"Resolve names"}</button><button type="button" className="desk-primary" disabled={busy||data.length>=50} onClick={()=>onChange(encodePool([...data,blank()]))}><Plus size={15}/>Add player</button></div></div>
 {showImport&&<div className="desk-import"><h4><FileText size={16}/> Import a roster</h4><p>CSV, TSV, pipe-delimited table, or JSON players array. Use the headers name, side, role, credits, ownership, captain, vice, positions, last_match, id. Missing values stay blank.</p><textarea aria-label="Roster import" value={source} onChange={e=>setSource(e.target.value)} rows={6} placeholder="Paste a structured table or JSON here"/><div className="desk-actions"><label className="desk-secondary">Choose CSV / JSON / TXT<input hidden type="file" accept=".csv,.tsv,.json,.txt" onChange={e=>{const file=e.target.files?.[0];if(file){if(file.size>100000){setNotice("File exceeds 100 KB");return;}void file.text().then(setSource).catch(()=>setNotice("Could not read file"));}}}/></label><button type="button" className="desk-primary" disabled={!source.trim()} onClick={()=>apply(source)}>Replace roster from import</button></div></div>}
 {notice&&<p role="status" className="desk-notice">{notice}</p>}
 <div className="desk-table-scroll"><table className="desk-roster"><thead><tr><th>Player / canonical ID</th><th>Side</th><th>Role</th><th>Credits</th><th>Selected %</th><th>C %</th><th>VC %</th><th>Batting positions</th><th>Last match</th><th aria-label="Remove"/></tr></thead><tbody>{data.map((r,i)=><tr key={i}><td><input aria-label={"Player name "+(i+1)} value={r.name} onChange={e=>update(i,"name",e.target.value)} placeholder="Name"/><input className="desk-id" aria-label={"Canonical ID "+(i+1)} value={r.id} onChange={e=>update(i,"id",e.target.value)} placeholder="Resolve ID"/>{!r.id&&(candidates[r.name]?.length??0)>0&&<select aria-label={"Archive candidates for "+r.name} className="desk-id" value="" onChange={e=>update(i,"id",e.target.value)}><option value="">Choose archive identity</option>{candidates[r.name].map(c=><option key={c.id} value={c.id}>{c.name} · {c.id}</option>)}</select>}</td><td><select aria-label="Team" value={r.side} onChange={e=>update(i,"side",e.target.value)}><option value="">Select</option><option value="A">{teamA||"Team A"}</option><option value="B">{teamB||"Team B"}</option></select></td><td><select aria-label="Role" value={r.role} onChange={e=>update(i,"role",e.target.value)}><option value="">—</option>{["WK","BAT","AR","BOWL"].map(v=><option key={v}>{v}</option>)}</select></td>{(["credits","ownership","captain","vice"] as const).map(k=><td key={k}><input aria-label={k+" for "+r.name} type="number" min="0" max={k==="credits"?50:100} step="0.01" value={r[k]} onChange={e=>update(i,k,e.target.value)} placeholder="—"/></td>)}<td><input aria-label="Historical batting positions" value={r.positions} onChange={e=>update(i,"positions",e.target.value)} placeholder="e.g. 2, 2, 3"/></td><td><select aria-label="Played last match" value={r.lastMatch} onChange={e=>update(i,"lastMatch",e.target.value)}><option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option></select></td><td><button type="button" aria-label={"Remove "+r.name} className="desk-icon" onClick={()=>onChange(encodePool(data.filter((_,j)=>j!==i)))}><Trash2 size={15}/></button></td></tr>)}</tbody></table>{!data.length&&<div className="desk-empty"><strong>No players registered</strong><p>Add the squad manually or import your contest table.</p></div>}</div>
 </div>;
}
