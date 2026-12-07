import unittest
from gl_engine.intelligence.fixture_intake import contest_inputs, workspace

class IntakeTest(unittest.TestCase):
    def snapshot(self):
        return {"schema":"disha.fixture-intake.v1","fixture_id":"test-ilt20","date":"2026-12-07","competition":"ILT20","gender":"male","format":"T20","teams":{"A":"A","B":"B"},"source":"test evidence","venue":{"name":"Test ground","pitch":"Balanced","good_for":"Pacers","weather":"Sunny","matches":1,"average":150,"first_average":150,"second_average":150,"pace_wickets":5,"spin_wickets":3},"form":{"A":["W"],"B":["L"]},"rules":{"credit_budget":100,"max_per_side":10,"role_limits":{r:[1,8] for r in ("WK","BAT","AR","BOWL")},"captain_multiplier":2,"vice_multiplier":1.5,"source":"test","scoring":"reference"},"players":[{"local_id":"local-1","name":"Player","role":"BAT","side":"A","credits":7,"ownership_pct":None,"captain_pct":None,"vice_pct":None,"batting_positions":[1,2],"past_status":"substitute"}],"contests":[{"fee":39,"capacity":62000,"filled":10190,"target_rank":62},{"fee":15,"capacity":18000,"filled":2805,"target_rank":18},{"fee":905,"capacity":104,"filled":35,"target_rank":None}],"notes":[]}
    def test_missing_values_and_unattested(self):
        d=workspace(self.snapshot())
        self.assertFalse(d["attested"])
        self.assertEqual(d["xi"],[])
        self.assertEqual(d["pool"].split(" | "),["local-1","Player","A","BAT","7","","","","1,2","no"])
    def test_dynamic_contests(self):
        rules,contests=contest_inputs(self.snapshot())
        self.assertEqual(contests,((39,62000,10190,62),(15,18000,2805,18)))
        self.assertEqual(rules["credit_budget"],100)
    def test_reject_invalid_previous_xi(self):
        with self.assertRaises(ValueError):
            workspace(self.snapshot(),previous_xi=["local-1"])
