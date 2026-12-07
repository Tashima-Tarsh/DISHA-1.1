import io,json
from gl_engine.intelligence.conditional_report import fingerprint,read

def test_report_is_bound_to_draft_and_owner():
    d={'id':'m','date':'2026-12-07','gender':'male','format':'ODI','pool':'sample','venue':'Newlands'}
    report={'status':'CONDITIONAL_PRE_TOSS_MODEL_RESEARCH','match_id':'m','match_date':d['date'],'format':'ODI','gender':'male'}
    class S3:
        def get_object(self,**kw):
            assert kw['Key']=='private-research/v1/00000000-0000-0000-0000-000000000001/pre-toss/1.json'
            return {'Body':io.BytesIO(json.dumps({'draft_sha256':fingerprint(d),'report':report}).encode())}
    owner='00000000-0000-0000-0000-000000000001'
    assert read(S3(),'bucket',owner,'1',d)==report
    assert read(S3(),'bucket',owner,'1',{**d,'pool':'changed'}) is None
