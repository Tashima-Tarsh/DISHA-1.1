"""Ensure new model routes are reachable through the deployed edge contract."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest


class ProductionRouterTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js required for CloudFront JS contract")
    def test_nested_model_routes_auth_and_methods(self):
        template = json.loads((Path(__file__).parents[1] / "infra/aws/production-edge.json").read_text())
        code = template["Resources"]["Router"]["Properties"]["FunctionCode"]["Fn::Sub"].replace(
            "${PublicHost}", "disha.example"
        )
        case = r"""
const assert=require('assert');
function invoke(path,method,auth=false) {
    const headers={host:{value:'disha.example'}};
    if(auth) headers.authorization={value:'synthetic-test'};
    return handler({request:{uri:path,method,headers}});
}
assert.equal(invoke('/api/model/t20/scenario','POST').uri,'/app-v1/app/t20/scenario');
assert.equal(invoke('/api/model/t20/scenario','GET').statusCode,405);
assert.equal(invoke('/api/model/t20/bayes-quantum','GET').uri,'/app-v1/app/t20/bayes-quantum');
assert.equal(invoke('/api/model/t20/bayes-quantum','POST',true).uri,'/app-v1/app/t20/bayes-quantum');
assert.equal(invoke('/api/model/contest/rank-calibration','POST').statusCode,401);
assert.equal(invoke('/api/model/contest/rank-calibration','POST',true).uri,'/app-v1/private/contest/rank-calibration');
assert.equal(invoke('/api/model/ownership/estimation-status','GET').uri,'/app-v1/app/ownership/estimation-status');
assert.equal(invoke('/api/model/ownership/estimation-status','POST').statusCode,405);
assert.equal(invoke('/api/model/evidence/query','POST').uri,'/app-v1/app/evidence/query');
assert.equal(invoke('/api/model/evidence/query','GET').statusCode,405);
assert.equal(invoke('/api/model/prediction-skills/registry','GET').uri,'/app-v1/app/prediction-skills/registry');
assert.equal(invoke('/api/model/prediction-skills/registry','POST').statusCode,405);
assert.equal(invoke('/api/model/t20/random','POST').statusCode,404);
assert.equal(invoke('/api/model/readiness','GET').uri,'/app-v1/app/readiness');
assert.equal(invoke('/api/model/model-candidates','GET').uri,'/app-v1/app/model-candidates');
assert.equal(invoke('/api/model/model-candidates','POST').statusCode,405);
assert.equal(invoke('/api/model/bbl/matchday','POST').uri,'/app-v1/app/bbl/matchday');
assert.equal(invoke('/api/model/research','POST').statusCode,401);
"""
        subprocess.run(["node", "-e", code + "\n" + case], check=True, timeout=15)

