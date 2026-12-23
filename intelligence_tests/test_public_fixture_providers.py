"""Synthetic protocol fixtures; live source integration is independently smoke-tested on AWS."""
import json
from gl_engine.providers.espn_site import extract_rosters, player, toss_from_notes
from gl_engine.providers.cricbuzz_web import parse_records, normalize
from gl_engine.intelligence.fixture_feed import provider_registry, reconcile
from gl_engine.intelligence.historical_warehouse import quality_report


def athlete(number):
    return {"id":str(number),"displayName":f"Player {number}","position":{"name":"Bowler"},
            "links":[{"href":f"https://www.espncricinfo.com/ci/content/player/{number}.html"}]}


def test_exact_register_namespace_and_ambiguity():
    register=provider_registry(b"identifier,key_cricinfo,key_cricinfo_2,key_cricinfo_3\nabc123,10,20,\ndef456,10,,30\n")
    assert register=={"20":"abc123","30":"def456"}
    assert player(athlete(20),register)["canonical_id"]=="abc123"
    unverified=athlete(20);unverified["links"]=[]
    assert player(unverified,register)["canonical_id"] is None


def test_starter_flags_not_squads_and_22_unique_players():
    match={"team_ids":["1","2"],"teams":["A","B"]}
    summary={"squads":[{"team":{"id":"1"},"athletes":[athlete(1)]}],"rosters":[]}
    assert extract_rosters(summary,match)[0] is None
    summary["rosters"]=[{"team":{"id":str(i)},"roster":[{"athlete":athlete(n),"starter":True} for n in range((i-1)*11+1,i*11+1)]} for i in (1,2)]
    registry={str(n):f"canonical-{n}" for n in range(1,23)}
    xi,_=extract_rosters(summary,match,registry)
    assert [len(xi[k]) for k in ("A","B")]==[11,11]
    assert quality_report([{"provider":"espn_public","playing_xi":xi}])["exact_provider_identity_mappings"]==22
    summary["rosters"][1]["roster"][0]["starter"]=False
    assert extract_rosters(summary,match,registry)[0] is None
    assert toss_from_notes([{"type":"toss","text":"A, elected to field first"}],["A","B"])=={"winner":"A","decision":"bowl"}
    assert toss_from_notes([{"type":"toss","text":"C, elected to bat first"}],["A","B"]) is None


def test_cricbuzz_public_html_and_cross_provider_dedupe():
    row={"matchId":123,"team1":{"teamName":"A","teamId":1},"team2":{"teamName":"B","teamId":2},
         "startDate":"1797946200000","matchFormat":"T20","matchDesc":"1st T20I","state":"Preview"}
    html="<script>self.__next_f.push("+json.dumps([1,json.dumps(row)])+")</script>"
    records,_=parse_records(html)
    cb=normalize(records["123"])
    assert cb["format"]=="IT20" and cb["status"]=="UPCOMING"
    assert cb["playing_xi"] is None and cb["toss"] is None
    espn={**cb,"id":"espn_public:456","provider":"espn_public","provider_id":"456"}
    merged,quarantine=reconcile([cb,espn])
    assert len(merged)==1 and not quarantine
    assert {r["provider"] for r in merged[0]["provider_references"]}=={"espn_public","cricbuzz_web"}


def test_cricbuzz_schedule_discovers_all_series_and_reports_invalid_event():
    from gl_engine.providers.cricbuzz_web import CricbuzzWebClient,SCHEDULE,LIVE
    assert SCHEDULE.endswith("/upcoming-series/all")
    row={"matchId":123,"team1":{"teamName":"A","teamId":1},"team2":{"teamName":"B","teamId":2},
         "startDate":"1797946200000","matchFormat":"T20","seriesName":"Domestic league","state":"Preview"}
    class Source(CricbuzzWebClient):
        def page(self,url):
            if url==SCHEDULE:return {"123":row,"124":{"matchId":124}},{}
            assert url==LIVE
            return {},{}
    found,health=Source().discover()
    assert len(found)==1 and found[0]["competition"]=="Domestic league"
    assert health["invalid_events"]=={SCHEDULE:1}
