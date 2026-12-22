// Public fixture links carry only a server-generated record ID. No fixture data
// is bundled with the application, and no record is a verified match forecast.
const textFields = ["id","date","competition","gender","format","teamA","teamB","venue","pitch","source","pool","batFirst","budget","maxSide","captain","vice","rulesSource","ownershipWeight","evidenceText","weather","pitchType","paceWickets","spinWickets","venueMatches","firstAverage","secondAverage","venueAverage","teamAForm","teamBForm"] as const;
type FixtureInputs = Record<typeof textFields[number],string> & {xi:string[];attested:boolean;roleBounds:string[]};
const isRow=(value:unknown):value is Record<string,unknown> => !!value && typeof value==="object" && !Array.isArray(value);
const isId=(value:unknown):value is string => typeof value==="string" && /^[a-f0-9]{32}$/.test(value);
export function snapshotId(search:string):string|null{
 const value=new URLSearchParams(search).get("fixture");
 if(value!==null&&!isId(value))throw new Error("Invalid saved fixture link.");
 return value;
}
export function fixtureInputs(value:unknown):FixtureInputs{
 if(!isRow(value))throw new Error("Invalid fixture inputs.");
 const strings=Object.fromEntries(textFields.map(k=>{
  const v=value[k];
  if(typeof v!=="string"||v.length>(k==="pool"||k==="evidenceText"?30000:1000))throw new Error("Invalid fixture field: "+k);
  return [k,v];
 })) as Record<typeof textFields[number],string>;
 if(!Array.isArray(value.xi)||value.xi.length>22||value.xi.some(v=>typeof v!=="string")||
    !Array.isArray(value.roleBounds)||value.roleBounds.length!==8||value.roleBounds.some(v=>typeof v!=="string"))
   throw new Error("Invalid saved roster or role rules.");
 return {...strings,xi:[...value.xi] as string[],roleBounds:[...value.roleBounds] as string[],attested:false};
}
export function recordDraft(record:unknown, expectedId:string):FixtureInputs{
 if(!isRow(record)||record.record_id!==expectedId||record.kind!=="fixture"||record.public!==true||!isRow(record.report)||
    record.report.status!=="CALLER_SUPPLIED_FIXTURE_SNAPSHOT"||record.report.schema_version!==1||
    record.report.research_only!==true||record.report.live_xi_verified!==false)
   throw new Error("The record is not a public fixture snapshot.");
 const draft=fixtureInputs(record.report.draft);
 if(draft.id!==record.match_id)throw new Error("Fixture ID mismatch.");
 return draft;
}
export function fixtureLink(href:string,id:unknown):string{
 if(!isId(id))throw new Error("Invalid server fixture record ID.");
 const url=new URL(href);
 url.searchParams.set("fixture",id);
 url.hash="";
 return url.toString();
}
