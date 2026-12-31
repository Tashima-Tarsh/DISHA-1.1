import json
from pathlib import Path
import shutil
import subprocess
import pytest

def test_edge_workspace_routing():
    node=shutil.which("node")
    if node is None: pytest.skip("Node unavailable")
    template=json.loads((Path(__file__).resolve().parents[1]/"infra/aws/production-edge.json").read_text())
    code=template["Resources"]["Router"]["Properties"]["FunctionCode"]["Fn::Sub"].replace("${PublicHost}","disha1-1.thenitishkr.in")
    code+="""
const assert=require('node:assert/strict');
function route(uri, method, authenticated=true) {
  const headers={host:{value:'disha1-1.thenitishkr.in'}};
  if(authenticated)headers.authorization={value:'test-only'};
  return handler({request:{uri,method,headers}});
}
for(const method of ['GET','POST']) {
  assert.equal(route('/api/model/workspace',method).uri,'/app-v1/private/workspace');
  assert.equal(route('/api/model/workspace',method,false).statusCode,401);
}
assert.equal(route('/api/model/workspace','DELETE').statusCode,405);
assert.equal(route('/api/model/bbl/matchday','POST',false).uri,'/app-v1/app/bbl/matchday');
assert.equal(route('/api/model/lineup','POST',false).uri,'/app-v1/app/lineup');
assert.equal(route('/api/model/records','GET',false).uri,'/app-v1/app/records');
assert.equal(route('/api/model/provider-fixtures','GET',false).statusCode,401);
assert.equal(route('/api/model/ask','POST',false).statusCode,401);
for(const kind of ['provider-fixtures','explainability','pca','drift','calibration']) {
  assert.equal(route('/api/model/'+kind,'GET').uri,'/app-v1/private/'+kind);
  assert.equal(route('/api/model/'+kind,'GET',false).statusCode,401);
  assert.equal(route('/api/model/'+kind,'POST').statusCode,405);
}
assert.equal(route('/api/model/lineup','GET').statusCode,405);
assert.equal(route('/api/model/contest-field-upload','POST',false).statusCode,401);
assert.equal(route('/api/model/contest-field-upload','POST').uri,'/app-v1/private/contest-field-upload');
assert.equal(route('/api/model/contest-field-upload','GET').statusCode,405);
assert.equal(route('/api/model/fixtures','GET').uri,'/app-v1/private/fixtures');
assert.equal(route('/api/model/fixtures','GET',false).uri,'/app-v1/app/fixtures');
assert.equal(route('/api/model/fixtures','POST').statusCode,405);
assert.equal(route('/api/model/readiness','GET').uri,'/app-v1/private/readiness');
assert.equal(route('/api/model/readiness','GET',false).uri,'/app-v1/app/readiness');
assert.equal(route('/api/model/readiness','POST').statusCode,405);
assert.equal(route('/api/model/research','POST').uri,'/app-v1/private/research');
assert.equal(route('/api/model/research','POST',false).statusCode,401);
assert.equal(route('/api/model/research','GET').statusCode,405);
assert.equal(route('/api/history/deliveries','GET').uri,'/app-v1/app/history/deliveries');
assert.equal(route('/api/history/health','GET',false).uri,'/app-v1/app/history/health');
assert.equal(route('/api/history/research','POST').statusCode,405);
assert.equal(route('/api/history/matches','GET',false).uri,'/app-v1/app/history/matches');
const health=route('/api/health','GET',false);
assert.equal(health.statusCode,200);
assert.equal(JSON.parse(health.body.data).status,'EDGE_LIVE');
assert.equal(JSON.parse(health.body.data).backend,'EDGE_LIVE_BACKEND_NOT_VERIFIED');
assert.equal(JSON.parse(health.body.data).serving_revision,null);
assert.equal(health.headers['cache-control'].value,'no-store');
assert.equal(health.headers['content-type'].value,'application/json');
assert.equal(route('/api/health','HEAD',false).statusCode,200);
assert.equal(route('/api/health','POST',false).statusCode,405);
"""
    subprocess.run([node,"-e",code],check=True)
