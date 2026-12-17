import pytest
from gl_engine.intelligence.bbl_live_research import decode,forecast,restore
def test_artifact_checksum_fails_closed():
    with pytest.raises(ValueError,match="checksum"):decode(b"bad")
def test_forecast_rejects_missing_or_stale_fixture():
    with pytest.raises(ValueError):forecast({},{"research_only":True})
    r={"match_id":"test","match_date":"2025-12-14","source":"unit test","team_a":[],"team_b":[],"simulations":8,"seed":42,"research_only":True}
    with pytest.raises(ValueError,match="cutoff"):forecast({"cutoff":"2025-12-14"},r)
