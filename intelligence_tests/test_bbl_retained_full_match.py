import pytest
from scripts.audit_bbl_retained_full_match import run

def test_retained_joint_matrix_reconciles_and_does_not_claim_missing_evidence():
    ids=[str(i) for i in range(22)]
    row={"match_id":"test","player_ids":ids,"samples":[[10.]*22]*4,
         "actual_fantasy":dict.fromkeys(ids,10.),"team_totals":{"A":[100]*4,"B":[101]*4},
         "wickets":{"A":[5]*4,"B":[4]*4},"actual_totals":{"A":100,"B":101},
         "actual_wickets":{"A":5,"B":4}}
    doc={"schema_version":"disha.bbl.full-match-validation.v1","analyses":[row],"trajectories_per_match":4}
    result=run(doc)
    assert result["joint_energy_score"]==0
    assert result["fantasy_p10_p90_coverage"]==1
    assert result["legal_ball_ledger"]=="NOT_RETAINED"
    assert result["scientific_qualification"] is False
    row["player_ids"]=[ids[0]]*22
    with pytest.raises(ValueError):run(doc)
