import hashlib
import io
import json
import unittest

import numpy as np

from gl_engine.intelligence.contest_field import upload_ticket, read_field
from gl_engine.intelligence.contest_rank import estimate_rank

OWNER="12345678-1234-1234-1234-123456789abc"
OTHER="12345678-1234-1234-1234-123456789abd"

class FakeS3:
    def __init__(self,raw):
        self.raw=raw
        self.calls=[]
    def generate_presigned_url(self,operation,**kw):
        self.calls.append((operation,kw))
        return "https://example.invalid/signed-test"
    def get_object(self,**kw):
        self.calls.append(("get",kw))
        return {"ContentLength":len(self.raw),"Body":io.BytesIO(self.raw)}

class TestTransport(unittest.TestCase):
    def test_owner_key_signed_content_and_hash(self):
        raw=json.dumps({"entries":[]}).encode()
        ref={"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)}
        s3=FakeS3(raw)
        ticket=upload_ticket(s3,"bucket",OWNER,ref)
        params=s3.calls[0][1]["Params"]
        self.assertEqual(params["ContentLength"],len(raw))
        self.assertEqual(params["IfNoneMatch"],"*")
        self.assertIn(OWNER,params["Key"])
        self.assertEqual(read_field(s3,"bucket",OWNER,ref),{"entries":[]})
        read_field(s3,"bucket",OTHER,ref)
        self.assertIn(OTHER,s3.calls[-1][1]["Key"])
        self.assertNotEqual(params["Key"],s3.calls[-1][1]["Key"])
        with self.assertRaises(ValueError):
            upload_ticket(s3,"bucket","00000000-0000-0000-0000-000000000000",ref)
        with self.assertRaises(ValueError):
            read_field(s3,"bucket",OWNER,{**ref,"sha256":"0"*64})
        with self.assertRaises(ValueError):
            upload_ticket(s3,"bucket",OWNER,{**ref,"bytes":2**30})

    def test_batched_rank_includes_all_entries_and_negative_points(self):
        ids=[f"p{i}" for i in range(22)]
        x=np.tile(np.arange(-11,11,dtype=float),(24,1))
        timestamp="2026-12-19T10:00:00Z"
        mine={"entry_id":"mine","player_ids":ids[:11],"captain_id":ids[0],"vice_captain_id":ids[1],"mine":True,"observed_at":timestamp}
        same={**mine,"mine":False}
        higher={**same,"player_ids":ids[11:],"captain_id":ids[11],"vice_captain_id":ids[12]}
        entries=[mine]+[{**same,"entry_id":f"tie{i}"} for i in range(2049)]+[{**higher,"entry_id":"higher"}]
        r=estimate_rank(x,ids,entries,source="synthetic regression only",forecast_cutoff="2026-12-19T11:00:00Z",field_observed_at=timestamp,expected_entries=len(entries))
        self.assertEqual(r["opponent_entries"],2050)
        self.assertEqual(r["expected_rank"],2)
        self.assertEqual(r["sole_rank_one_probability"],0)
        with self.assertRaises(ValueError):
            estimate_rank(x,ids,entries+[entries[-1]],source="test",forecast_cutoff="2026-12-19T11:00:00Z",field_observed_at=timestamp)
