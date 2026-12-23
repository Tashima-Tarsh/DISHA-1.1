import hashlib
from pathlib import Path
import pytest
from gl_engine.intelligence import opening_pair_model,style_matchup_model,player_styles


def test_packaged_source_matched_artifacts_and_forward_metrics():
    source=Path("data/cricsheet/bbl_json.zip")
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    styles=player_styles.load_verified_styles()
    assert len(styles)>=44
    assert all(row["source_url"] and row["response_sha256"] for row in styles.values())
    opening=opening_pair_model.load_model()
    model=style_matchup_model.load_model()
    assert opening["archive_sha256"]==model["archive_sha256"]==digest
    assert opening["known_holdout_innings"]>0
    assert model["covered_classified_deliveries"]["holdout"]>0
    for key,g in model["groups"].items():
        h,s,p=key.split("|")
        result=style_matchup_model.matchup(model,h,s,p,"2027-01-01")
        assert sum(result["probabilities"].values())==pytest.approx(1)
        if g["eligible"]:
            assert g["model_log_loss"]<g["baseline_log_loss"]
            assert result["status"]=="HELDOUT_IMPROVED_STYLE_ESTIMATE"
        else:
            assert result["status"]=="PHASE_BASELINE_ONLY"
    assert style_matchup_model.matchup(model,"R","RHPace","DEATH","2024-01-01")["status"]=="NO_AS_OF_SAFE_STYLE_MODEL"


def test_canonical_style_id_has_precedence_over_name():
    styles=player_styles.load_verified_styles()
    pid=next(p for p,v in styles.items() if v["batting_hand"])
    row={"id":pid,"name":"deliberately not a matched alias"}
    player_styles.apply_styles([row])
    assert row["batting_hand"]==styles[pid]["batting_hand"]
