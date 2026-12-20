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
