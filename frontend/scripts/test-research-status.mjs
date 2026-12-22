import test from 'node:test'
import assert from 'node:assert/strict'
import { readinessLabel, recordPage } from '../src/components/researchStatus.ts'
test('readiness requires authenticated research runtime and explicit service state',()=>{
  const ok={owner_authenticated:true, service:'research-runtime',status:'RESEARCH_SERVICE_READY_NOT_PRODUCTION_CERTIFIED'}
  assert.equal(readinessLabel(ok),'Grand League engine ready')
  assert.equal(readinessLabel({...ok,status:'GRAND_LEAGUE_ENGINE_READY',scientific_certification_required:false}),'Grand League engine ready')
  for(const change of [{service:'edge'},{owner_authenticated:false},{status:'DEPENDENCIES_NOT_READY'}]) assert.match(readinessLabel({...ok,...change}),/unverified/)
})
test('private pages preserve opaque cursors and distinguish empty from invalid responses',()=>{
  assert.deepEqual(recordPage({records:[],next_token:null}),{items:[],next:''})
  const r={record_id:'a'.repeat(32)}
  assert.deepEqual(recordPage({records:[r],next_token:'a+b='}),{items:[r],next:'a+b='})
  for(const bad of [{},{records:[{}]},{records:[],next_token:1}]) assert.throws(()=>recordPage(bad))
})

import { readFileSync } from 'node:fs'
test('lifecycle prepares before toss and reserves final recomputation for confirmed inputs',()=>{
  const workflow=JSON.parse(readFileSync(new URL('../../n8n/disha-scientific-lifecycle.json',import.meta.url),'utf8'))
  function step(node,input){return new Function('$input',node.parameters.jsCode)({first:()=>({json:input})})[0].json}
  const prepare=input=>step(workflow.nodes[2],step(workflow.nodes[1],input))
  const pre=prepare({match_id:'m',source_evidence:true})
  assert.equal(pre.status,'PRE_TOSS_PREPARATION_READY')
  assert.equal(pre.pre_toss_preparation_allowed,true)
  assert.equal(pre.final_lineup_recompute_allowed,false)
  const post=prepare({match_id:'m',source_evidence:true,confirmed_xi:true,confirmed_toss:true})
  assert.equal(post.status,'POST_TOSS_INPUTS_REPORTED_READY')
  assert.equal(post.final_lineup_recompute_allowed,true)
  assert.equal(post.scientific_certification_required,false)
  assert.equal(prepare({match_id:'m'}).status,'MATCH_INPUTS_INCOMPLETE')
})
