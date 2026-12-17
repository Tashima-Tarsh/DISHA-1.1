from scripts.run_bbl_nested_retrospective import prior_matches, paired_ci, FrequencyModel
import numpy as np

def test_strict_prior_availability():
    rows=[{"day":"2024-01-01","available":"2024-01-02"},{"day":"2024-01-01","available":"2025-01-01"},{"day":"2025-01-01","available":"2024-01-01"}]
    assert prior_matches(rows,"2025-01-01")==rows[:1]

def test_free_hit_and_probability_sum():
    m=FrequencyModel([{"rows":[("POWERPLAY",True,"b","c",1)]}])
    p=m.predict("POWERPLAY",True,"b","c",25.)
    assert np.isclose(p.sum(),1)
    assert p[6]==0

def test_paired_uncertainty_keeps_match_alignment():
    rows=[{"match_id":str(i),"log_loss":1.0,"baseline_log_loss":1.2,"brier":.5,"baseline_brier":.6} for i in range(5)]
    assert paired_ci(rows)["log_loss"]["ci95"][1]<0
