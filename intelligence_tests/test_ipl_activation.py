import json
import zipfile
import pytest

from gl_engine.intelligence.ipl_activation import train_evaluate, activation_probabilities


def test_recorded_activation_model_has_disjoint_frozen_cohorts(tmp_path):
    path=tmp_path/"ipl.zip"
    with zipfile.ZipFile(path,"w") as z:
        for year in (2023,2024,2025,2026):
            for match in range(3):
                day=f"{year}-04-0{match+1}"
                first={"team":"A","overs":[{"deliveries":[{"replacements":{"match":[{"reason":"impact_player","team":"A"}]}}]}]}
                second={"team":"B","overs":[{"deliveries":[{}]}]}
                doc={"meta":{"created":day},"info":{"match_type":"T20","gender":"male","overs":20,
                    "balls_per_over":6,"event":{"name":"Indian Premier League"},"dates":[day],"teams":["A","B"],
                    "outcome":{"winner":"A"}},"innings":[first,second]}
                z.writestr(f"{year}-{match}.json",json.dumps(doc))
    a=train_evaluate(path)
    assert a["fit_matches"]==6
    assert a["validation"]["matches"]==a["test"]["matches"]==3
    assert a["selected_on_validation"]=="conditional"
    assert a["test"]["conditional"]["brier"]<a["test"]["pooled"]["brier"]
    assert a["conditional_probabilities"]=={"bat_first":7/8,"chase":1/8}
    p=activation_probabilities(a,fixture_date="2026-12-19")
    assert p["player_specific"] is False and p["applied_to_simulation"] is False
    with pytest.raises(ValueError,match="cutoff"):
        activation_probabilities(a,fixture_date="2026-12-17")
