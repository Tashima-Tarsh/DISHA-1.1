from gl_engine.intelligence.opening_pair_model import fit,predict


def test_opening_pair_model_rejects_unverified_group_and_future_leakage():
    rows=[("2024-01-01",str(i),"LR",50) for i in range(40)]
    rows += [("2024-02-01",str(i),"RR",20) for i in range(40)]
    rows += [("2025-01-01",str(i),"LR",50) for i in range(20)]
    rows += [("2025-02-01",str(i),"RR",20) for i in range(20)]
    artifact=fit(rows,"2025-01-01")
    styles={"a":{"batting_hand":"L"},"b":{"batting_hand":"R"}}
    assert predict(artifact,["a","b"],styles,"2025-03-01")["status"]=="HELDOUT_IMPROVED_OPENING_PAIR_ESTIMATE"
    assert predict(artifact,["a","missing"],styles,"2025-03-01")["status"]=="POOLED_BASELINE_ONLY"
    assert predict(artifact,["a","b"],styles,"2024-03-01")["status"]=="NO_AS_OF_SAFE_OPENING_MODEL"
