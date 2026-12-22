import test from "node:test";
import assert from "node:assert/strict";
import { matchdayResult } from "../src/saas/matchday.ts";
const pending={specialist_runtime:{status:"worker_pending",applied:false},retry_after_seconds:2};
const complete={players:Array.from({length:22},(_,id)=>({id:String(id)})),storage:{record_id:"analysis"},specialist_runtime:{status:"applied",applied:true}};
test("pending worker is polled with the identical fixture until complete",async()=>{
  const payload={fixture:{match_id:"fixture"},model_candidate:"ensemble"};
  let requests=0; const waits=[];
  const result=await matchdayResult(async(path,body)=>{assert.equal(path,"model/matchday");assert.equal(body,payload);return ++requests===1?pending:complete;},payload,()=>{},async ms=>{waits.push(ms);});
  assert.equal(result,complete);assert.equal(requests,2);assert.deepEqual(waits,[2000]);
});
test("never returns a pending result as completed",async()=>{
  let requests=0;
  await assert.rejects(matchdayResult(async()=>{requests++;return pending;},{},()=>{},async()=>{}),/still processing/);
  assert.equal(requests,5);
});
test("rejects a response missing the player simulation",async()=>{
  await assert.rejects(matchdayResult(async()=>({status:"success"}),{}),/complete player simulation/);
});
