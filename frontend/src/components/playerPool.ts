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
 if(!raw.length||raw.length>100)throw new Error("Import 1–100 players.");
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
