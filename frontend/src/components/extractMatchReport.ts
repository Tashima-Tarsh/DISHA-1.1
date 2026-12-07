import { encodePool, type PoolRow } from "./PlayerIntake";

type Fields=Record<string,string>;
export function parseExtractedReport(text:string):{fields:Fields;pool:string;warnings:string[]}{
 if(text.length>30000)throw new Error("Report exceeds 30,000 characters.");
 const clean=(s:string)=>s.trim().replace(/^#{1,6}\s+/,"").replace(/\*\*/g,"").trim();
 const sections:{title:string;lines:string[]}[]=[];
 let current={title:"",lines:[] as string[]};
 for(const raw of text.split(/\r?\n/)){
   const line=clean(raw);
   if(!line||/^\|[\s|:-]*\|$/.test(line)||/^[-:|\s]+$/.test(line))continue;
   if(/^#{2,6}\s+/.test(raw.trim())&&!/^\d+(?:\.\d+)?$/.test(line)){
     sections.push(current);current={title:line.replace(/^\d+\.\s*/,""),lines:[]};
   }else if(line.includes("|")){
     const cells=line.replace(/^\|/,"").replace(/\|$/,"").split("|").map(x=>x.trim());
     current.lines.push(...cells);
   }else current.lines.push(line);
 }
 sections.push(current);
 const fields:Fields={};const warnings:string[]=[];
 const match=sections.find(s=>/^match information$/i.test(s.title));
 if(!match)throw new Error("No Match information section found. Use the labeled extracted-report format or roster import.");
 const pair=(lines:string[],label:string)=>{const i=lines.findIndex(x=>x.toLowerCase()===label.toLowerCase());return i>=0?lines[i+1]??"":""};
 const fixture=pair(match.lines,"Match");
 const teams=fixture.split(/\s+(?:vs\.?|v\.?)\s+/i);
 if(teams.length!==2||teams.some(x=>!x.trim()))throw new Error("Match must identify two sides, separated by vs.");
 fields.teamA=teams[0];fields.teamB=teams[1];
 for(const [label,key] of [["Venue","venue"],["Weather","weather"],["Pitch","pitchType"],["Platform","source"],["Format","format"]]){
   const value=pair(match.lines,label);if(value)fields[key]=value;
 }
 if(fields.format&&!["ODI","T20","IT20","T10"].includes(fields.format.toUpperCase()))throw new Error("Unrecognized match format");
 if(fields.format)fields.format=fields.format.toUpperCase();
 const goodFor=pair(match.lines,"Good for");if(goodFor)fields.pitch="Good for: "+goodFor;
 const venue=sections.find(s=>/^venue statistics/i.test(s.title));
 if(venue){
   const sample=venue.lines.join(" ").match(/last\s+(\d+)\s+(?:ODI|T20|T10|IT20)?\s*matches/i);
   if(sample)fields.venueMatches=sample[1];
   for(const [label,key] of [["First innings average","firstAverage"],["Second innings average","secondAverage"],["Average runs","venueAverage"],["Pacers","paceWickets"],["Spinners","spinWickets"]]){
     const v=pair(venue.lines,label).match(/^\d+(?:\.\d+)?/);if(v)fields[key]=v[0];
   }
 }
 const wicket=sections.find(s=>/^wicket distribution/i.test(s.title));
 if(wicket){for(const [label,key] of [["Pacers","paceWickets"],["Spinners","spinWickets"]]){const v=pair(wicket.lines,label).match(/^\d+/);if(v)fields[key]=v[0];}}
 const playerMap=new Map<string,PoolRow>();
 const missing=(x:string)=>/^(?:—|-|not visible|unavailable|n\/a)$/i.test(x)?"":x;
 const sideOf=(title:string)=>title.toLowerCase().includes(fields.teamA.toLowerCase())?"A":title.toLowerCase().includes(fields.teamB.toLowerCase())?"B":"";
 for(const sec of sections){
   const side=sideOf(sec.title);
   if(!side)continue;
   const form=sec.lines.find(x=>/^\d+\s+(wins?|losses?)$/i.test(x));if(form)fields[side==="A"?"teamAForm":"teamBForm"]=form;
   const last=/played last match/i.test(sec.title),other=/other players/i.test(sec.title);
   if(!last&&!other)continue;
   const start=sec.lines.findIndex(x=>/^captain\s*%$/i.test(x));
   if(start<0){warnings.push("Could not read player headings: "+sec.title);continue;}
   const cells=sec.lines.slice(start+1);
   const numbered=sec.lines.slice(0,start).some(x=>/^no\.?$/i.test(x));
   const stride=numbered?6:5;
   for(let i=0;i+stride<=cells.length;i+=stride){
     const offset=numbered?1:0;
     if(numbered&&!/^\d+$/.test(cells[i]))break;
     const [name,role,credits,ownership,captain]=cells.slice(i+offset,i+offset+5);
     if(!name||!["WK","BAT","AR","BOWL"].includes(role))break;
     const row:PoolRow={id:"",name,side,role,credits:missing(credits),ownership:missing(ownership),captain:missing(captain),vice:"",positions:"",lastMatch:last?"yes":"no"};
     playerMap.set(side+"|"+name.toLowerCase(),row);
   }
 }
 for(const sec of sections){
   const side=sideOf(sec.title);if(!side||!/historical batting order/i.test(sec.title))continue;
   const start=sec.lines.findIndex(x=>/^position 3$/i.test(x));if(start<0)continue;
   for(let i=start+1;i+3<sec.lines.length;i+=4){
     const [name,...pos]=sec.lines.slice(i,i+4);const row=playerMap.get(side+"|"+name.toLowerCase());
     if(row)row.positions=pos.map(missing).filter(Boolean).join(", ");
   }
 }
 const players=[...playerMap.values()];
 if(!players.length)throw new Error("No player rows recognized. Use structured roster import instead.");
 if(players.length>50)throw new Error("Report contains more than 50 players.");
 if(!fields.date)warnings.push("Enter the actual fixture date and identifier; countdown text is not a date.");
 if(players.some(p=>!p.credits))warnings.push("Some credits are missing.");
 return {fields,pool:encodePool(players),warnings};
}
