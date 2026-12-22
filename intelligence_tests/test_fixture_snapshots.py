import io
import unittest
from gl_engine.intelligence import fixture_snapshots, research_records
from gl_engine.intelligence.workspace_schema import FIELDS, EXTRA_FIELDS

class Duplicate(Exception):
    response={"Error":{"Code":"PreconditionFailed"}}

class S3:
    def __init__(self): self.items={}
    def put_object(self, **kwargs):
        key = kwargs["Key"]
        assert kwargs["IfNoneMatch"]=="*"
        if key in self.items: raise Duplicate()
        self.items[key]=kwargs["Body"]
    def get_object(self, **kwargs):
        raw=self.items[kwargs["Key"]]
        return {"Body":io.BytesIO(raw),"ContentLength":len(raw)}

def draft(match_id="provider:123"):
    v={k:"" for k in FIELDS | EXTRA_FIELDS}
    v.update(id=match_id,date="2027-03-01",competition="T20 Cup",gender="male",format="T20",teamA="Side A",teamB="Side B",venue="Ground",source="Source supplied",pool="abc12345 | Player | A | WK | 8 | 30 |  |  |  | ",xi=[],attested=False,roleBounds=[""]*8)
    return v

class SnapshotTest(unittest.TestCase):
    def setUp(self): self.s3=S3(); self.owner=research_records.PUBLIC_OWNER
    def save(self, d, research=True): return fixture_snapshots.save_fixture(self.s3,"bucket",self.owner,{"draft":d,"research_only":research})
    def test_roundtrip_immutable_generic_fixture(self):
        d=draft()
        a=self.save(d)
        b=self.save(d)
        self.assertEqual(a,b)
        record=research_records.load(self.s3,"bucket",self.owner,a["record_id"])
        self.assertEqual(record["report"]["draft"],d)
        self.assertEqual(record["match_id"],d["id"])
        self.assertTrue(record["public"])
        self.assertFalse(record["report"]["live_xi_verified"])
        d["pool"]=d["pool"].replace("30","40")
        c=self.save(d)
        self.assertNotEqual(a["record_id"],c["record_id"])
        self.assertEqual(len(self.s3.items),2)
    def test_other_fixtures_and_private_boundary(self):
        a=self.save(draft("cricket:987"))
        b=self.save(draft("other-456"))
        self.assertNotEqual(a["record_id"],b["record_id"])
        self.assertTrue(all(research_records.PUBLIC_OWNER in k for k in self.s3.items))
        with self.assertRaises(KeyError):
            research_records.load(self.s3,"bucket","aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",a["record_id"])
    def test_reject_invalid_or_verified_claims(self):
        for changes in ({"id":"../bad"},{"pool":"not a player"},{"attested":True},{"xi":["nonexistent"]},{"teamA":"Side B"},{"source":""},{"pool":"abc | Name | A | BAT | NaN | 1"}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                self.save({**draft(),**changes})
        with self.assertRaises(ValueError): self.save(draft(),False)
        self.assertEqual(self.s3.items,{})
if __name__=="__main__": unittest.main()
