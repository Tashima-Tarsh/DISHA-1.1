"""Verify fitted distribution serialization and reject invalid artifacts."""
from pathlib import Path
import json
import pytest
from edge.model.distributions import Family, load, save


def test_empirical_families_json_structure():
    fam_path = Path(__file__).parent.parent / "artifacts" / "families.json"
    assert fam_path.is_file()
    families = load(fam_path)
    assert len(families) == 20
    for role in ["BAT", "BOWL", "AR", "WK"]:
        assert (role, 0) in families
        assert (role, 30) in families
        fam = families[(role, 0)]
        assert isinstance(fam, Family)
        assert fam.name in ("gamma", "lognormal", "weibull", "skewnorm", "exgaussian")
        assert fam.ks < 0.25


def test_round_trip_and_invalid_artifacts(tmp_path):
    p = tmp_path / "families.json"
    expected = {("BAT", 0): Family("gamma", (2.0, 0.0, 1.0), 0.1)}
    save(expected, p)
    assert load(p) == expected
    document = json.loads(p.read_text())
    document["families"].append(document["families"][0])
    p.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="Duplicate"):
        load(p)
    document["families"].pop()
    document["families"][0]["params"][-1] = -1
    p.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="Invalid fitted"):
        load(p)


def test_pickle_is_never_loaded(tmp_path):
    p = tmp_path / "families.pkl"
    p.write_bytes(b"not a trusted artifact")
    with pytest.raises(ValueError, match="Only JSON"):
        load(p)
    with pytest.raises(ValueError, match="Legacy pickle"):
        load(p.with_suffix(".json"))
