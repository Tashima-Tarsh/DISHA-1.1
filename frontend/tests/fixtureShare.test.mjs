import test from "node:test";
import assert from "node:assert/strict";
import {fixtureInputs, fixtureLink, recordDraft, snapshotId} from "../src/components/fixtureShare.ts";

const fields=["id","date","competition","gender","format","teamA","teamB","venue","pitch","source","pool","batFirst","budget","maxSide","captain","vice","rulesSource","ownershipWeight","evidenceText","weather","pitchType","paceWickets","spinWickets","venueMatches","firstAverage","secondAverage","venueAverage","teamAForm","teamBForm"];
function draft(id){return {...Object.fromEntries(fields.map(k=>[k,""])),id,teamA:"a",teamB:"b",source:"source",xi:["abc"],attested:true,roleBounds:Array(8).fill(""),history:[{"not":"trusted"}]};}
const id="b".repeat(32);
test("arbitrary fixture input is selected and re-attestation required",()=>{
 for(const match of ["source:123","other:456","local-789"]){
  const d=fixtureInputs(draft(match));
  assert.equal(d.id,match);
  assert.equal(d.attested,false);
  assert.deepEqual(d.xi,["abc"]);
  assert.ok(!("history" in d));
 }
});
test("server-generated URL roundtrip",()=>{
 const link=fixtureLink("https://example.test/?other=1#old",id);
 assert.equal(snapshotId(new URL(link).search),id);
 assert.equal(snapshotId(""),null);
 assert.throws(()=>snapshotId("?fixture=bad"));
 assert.throws(()=>fixtureLink("https://example.test/","cricbuzz:123"));
});
test("only a matching public fixture record is loaded",()=>{
 const record={kind:"fixture",public:true,record_id:id,match_id:"source:123",report:{schema_version:1,status:"CALLER_SUPPLIED_FIXTURE_SNAPSHOT",research_only:true,live_xi_verified:false,draft:draft("source:123")}};
 assert.equal(recordDraft(record,id).id,"source:123");
 assert.throws(()=>recordDraft({...record,public:false},id));
 assert.throws(()=>recordDraft({...record,kind:"analysis"},id));
 assert.throws(()=>recordDraft({...record,match_id:"different"},id));
 assert.throws(()=>recordDraft(record,"a".repeat(32)));
});
