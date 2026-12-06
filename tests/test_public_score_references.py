"""Factual published reference checks, not an archived contest payout replay."""
from gl_engine.evidence_scoring import FIELDS,score_evidence

# Published source: https://www.dream11.com/cricket/fantasy/ipl-2026
# 2026-12-03 public calculations, based on Cricsheet.
def test_public_ipl_2026_references():
    refs=[
        ("https://www.dream11.com/cricket/match/delhi-capitals-vs-punjab-kings-ipl-2026-match-35",
         "WK",{"runs":152,"balls_faced":67,"fours":16,"sixes":9},296),
        ("https://www.dream11.com/cricket/match/sunrisers-hyderabad-vs-delhi-capitals-ipl-2026-match-31",
         "BAT",{"runs":135,"balls_faced":68,"fours":10,"sixes":10,"catches":2},277),
    ]
    for source,role,observed,expected in refs:
        stats={**dict.fromkeys(FIELDS,0),**observed}
        got=score_evidence(match_format="T20",role=role,appearance="STARTING_XI",
                           stats=stats,dismissed=False,evidence_source=source)
        assert got["base_points"]==expected
        assert got["historical_contest_reconciled"] is False
