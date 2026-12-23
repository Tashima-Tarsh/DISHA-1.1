import pytest

from gl_engine.intelligence.bbl_identity import IdentityRegistry
from gl_engine.intelligence.coverage_preflight import preflight
from gl_engine.intelligence.evidence import HistoricalEvidence, VERSION
from gl_engine.intelligence.delivery import OUTCOMES


PEOPLE = b"""identifier,name,unique_name,key_cricinfo,key_cricinfo_2
1b04e02b,TS Rogers,TS Rogers,627627,
7f232d46,TF Rogers,TF Rogers,1137283,
00cda8e4,SM Elliott,SM Elliott,1219974,
13f8d4b5,SJ Elliott,SJ Elliott,53638,
7a19c125,M Hennig,M Hennig,1446921,
"""


def evidence():
    return HistoricalEvidence({
        "version": VERSION, "gender": "male", "as_of": "2026-12-04",
        "aliases": {"t rogers": ["1b04e02b", "7f232d46"],
                    "ts rogers": ["1b04e02b"],
                    "s elliott": ["00cda8e4", "13f8d4b5"]},
        "players": {"1b04e02b": {}, "00cda8e4": {}}})


class Model:
    index = {"batter=1b04e02b": 0, "bowler=1b04e02b": 1,
             "batter=00cda8e4": 2, "bowler=00cda8e4": 3}


def test_registry_distinguishes_names_and_reports_missing_observations():
    result = preflight([
        {"name": "TS Rogers"}, {"name": "SM Elliott"}, {"name": "Matt Hennig", "id": "7a19c125"},
    ], evidence=evidence(), registry=IdentityRegistry(PEOPLE), model=Model(),
           allow_population_prior=True)
    assert [p["id"] for p in result["players"]] == ["1b04e02b", "00cda8e4", "7a19c125"]
    assert result["players"][-1]["status"] == "RESOLVED_NO_HISTORICAL_OBSERVATIONS"
    assert result["without_historical_observations"] == ["7a19c125"]


def test_missing_model_coverage_fails_before_simulation():
    with pytest.raises(ValueError, match="Missing historical player coverage: 00cda8e4"):
        preflight([{"name": "TS Rogers"}, {"name": "SM Elliott"}],
                  evidence=evidence(), registry=IdentityRegistry(PEOPLE),
                  model=type("M", (), {"index": {"batter=1b04e02b": 0, "bowler=1b04e02b": 1}})())


def test_ambiguous_name_without_registry_mapping_fails_closed():
    data = evidence()
    data.data["aliases"] = {}
    with pytest.raises(ValueError, match="unresolved identity"):
        preflight([{"name": "Unknown Player"}], evidence=data,
                  registry=IdentityRegistry(PEOPLE), model=Model())
