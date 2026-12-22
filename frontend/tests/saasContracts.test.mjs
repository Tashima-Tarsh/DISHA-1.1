import {readFileSync} from "node:fs";
import test from "node:test";
import assert from "node:assert/strict";
import { readinessFrom, parseJsonObject } from "../src/saas/types.ts";
import { sourceReportedFixture } from "../src/components/xiEvidence.ts";

test("readiness distinguishes artifact availability from calibration", () => {
  const state = readinessFrom({status:"GRAND_LEAGUE_ENGINE_READY",model_artifacts:{a:{available:true},b:{available:true},c:{available:true},d:{available:true}},qualified_production_model:false,full_fantasy_calibrated:false,contest_rank_calibration:{actual_calibration_established:false}});
  assert.deepEqual(state,{status:"GRAND_LEAGUE_ENGINE_READY",modelArtifactsAvailable:4,qualified:false,fantasyCalibrated:false,rankCalibrated:false,workerOnline:null,specialistCohorts:null});
});

test("evidence JSON rejects arrays and scalar inputs",()=>{
  assert.deepEqual(parseJsonObject('{"research_only":true}'),{research_only:true});
  for(const value of ["[]","null","true","42"]){assert.throws(()=>parseJsonObject(value));}
});

test("valid GL side splits do not change evidence semantics",()=>{
  const teams=["A","B"].map(team=>({team,players:Array.from({length:11},(_,i)=>({id:`${team}${i}`,name:`${team}${i}`,role:"BAT"}))}));
  const fixture=sourceReportedFixture({matchId:"source:1",matchDate:"2026-12-22",gender:"male",format:"T20",source:"test",tossWinner:"A",tossDecision:"bowl",fresh:true,teams});
  assert.equal(fixture.fixture.xi_confirmed,false);
  assert.equal(fixture.fixture.team_a[0].id,"B0");
});

test("public analysis does not advertise authenticated model selection",()=>{
  const source=readFileSync(new URL("../src/saas/Analysis.tsx",import.meta.url),"utf8");
  assert.match(source,/IAM-authenticated API/);
  assert.doesNotMatch(source,/value="ensemble"/);
});

test("worker health does not imply predictive qualification",()=>{
  const state=readinessFrom({specialist_worker:{worker_online:true,cohorts:{a:{status:"verified_bundle"},b:{status:"receipt_check_failed"}}}});
  assert.equal(state.workerOnline,true); assert.equal(state.specialistCohorts,1); assert.equal(state.qualified,false);
});

test("evidence workspace connects to the existing live retrieval endpoint",()=>{
  const source=readFileSync(new URL("../src/saas/Evidence.tsx",import.meta.url),"utf8");
  assert.match(source,/request\("model\/evidence\/query",/);
  assert.match(source,/source_sha256/);
});
