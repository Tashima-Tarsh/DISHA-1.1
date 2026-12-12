"""Scope regression tests. Controlled unit fixtures are never training data."""
import json
import pytest
from gl_engine.intelligence.delivery import train, DeliveryModel, _eligible, format_phase
from gl_engine.intelligence.evidence import build_evidence, HistoricalEvidence
from test_delivery_training import archive

@pytest.mark.parametrize("gender", ["male","female"])
@pytest.mark.parametrize("fmt,overs,phases", [("T20",20,(0,6,15)),("ODI",50,(0,10,40)),("T10",10,(0,3,8))])
def test_training_and_evidence_scope(tmp_path,gender,fmt,overs,phases):
    root=archive(tmp_path)
    for p in root.glob("*.json"):
        d=json.loads(p.read_text())
        d["info"].update(gender=gender,match_type=fmt,overs=overs,venue="Unit fixture venue")
        for row,over in zip(d["innings"][0]["overs"],phases):
            row["over"]=over
        p.write_text(json.dumps(d))
    result=train(root,gender=gender,match_format=fmt,min_rows=9)
    assert result["match_format"]==fmt
    assert result["gender"]==gender
    assert result["counts"]=={"train":27,"calibration":27,"test":27}
    assert DeliveryModel(result).match_format==fmt
    evidence=HistoricalEvidence(build_evidence([root],gender=gender,match_format=fmt))
    assert evidence.match_format==fmt
    assert evidence.data["matches"]==3
    wrong="ODI" if fmt!="ODI" else "T20"
    with pytest.raises(ValueError):
        train(root,gender=gender,match_format=wrong,min_rows=9)

def test_it20_in_t20_scope():
    info={"match_type":"IT20","gender":"female","overs":20,"balls_per_over":6}
    assert _eligible(info,"female","T20")
    assert not _eligible(info,"female","ODI")
    assert not _eligible(info,"male","T20")

def test_phase_agreement():
    assert format_phase(15,"T20")=="DEATH"
    assert format_phase(39,"ODI")=="MIDDLE"
    assert format_phase(40,"ODI")=="DEATH"

def test_refit_not_silently_certified(tmp_path):
    with pytest.raises(ValueError,match="refit"):
        train(tmp_path,gender="male",match_format="ODI",refit_all=True)


def test_legacy_aws_odi_format_and_conflict(tmp_path):
    root=archive(tmp_path)
    for p in root.glob("*.json"):
        d=json.loads(p.read_text())
        d["info"].update(match_type="ODI",overs=50)
        for row,over in zip(d["innings"][0]["overs"],(0,10,40)):
            row["over"]=over
        p.write_text(json.dumps(d))
    model=train(root,gender="male",match_format="ODI",min_rows=9)
    evidence=build_evidence([root],gender="male",match_format="ODI")
    for obj,loader in [(model,DeliveryModel),(evidence,HistoricalEvidence)]:
        obj["format"]=obj.pop("match_format")
        assert loader(obj).match_format=="ODI"
        obj["match_format"]="T20"
        with pytest.raises(ValueError):
            loader(obj)
