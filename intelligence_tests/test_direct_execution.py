import hashlib
import json
from datetime import date
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gl_engine.intelligence.api import router
from gl_engine.intelligence.pipeline import Fixture, analyze_fixture, model_status
from gl_engine.intelligence.delivery import OUTCOMES, train, save_json


def fixture():
    ids=[f"{i:08x}" for i in range(22)]
    return {"match_id":"unit-fixture","match_date":"2024-04-01","gender":"male",
            "format":"T20","source":"unit-test record","xi_confirmed":True,
            "batting_first_confirmed":True,
            "team_a":[{"id":i,"name":f"P {i}"} for i in ids[:11]],
            "team_b":[{"id":i,"name":f"P {i}"} for i in ids[11:]],
            "bowling_attack_a":ids[:5],"bowling_attack_b":ids[11:16]}


def archive(tmp_path):
    ids=[p["id"] for p in fixture()["team_a"]+fixture()["team_b"]]
    source=tmp_path/"archive";source.mkdir()
    people={i:i for i in ids}
    for j,d in enumerate(("2024-01-01","2024-02-01","2024-03-01")):
        overs=[]
        for o in (0,6,15):
            deliveries=[]
            for i,bat in enumerate(ids):
                for outcome in OUTCOMES:
                    row={"batter":bat,"bowler":ids[(i+11)%22],"runs":{"batter":0,"extras":0,"total":0}}
                    if outcome in ("WIDE","NO_BALL"):
                        row["runs"].update(extras=1,total=1)
                        row["extras"]={"wides" if outcome=="WIDE" else "noballs":1}
                    elif outcome=="WICKET":
                        row["wickets"]=[{"kind":"bowled","player_out":bat}]
                    else: row["runs"].update(batter=int(outcome),total=int(outcome))
                    deliveries.append(row)
            overs.append({"over":o,"deliveries":deliveries})
        doc={"info":{"match_type":"T20","gender":"male","overs":20,"balls_per_over":6,"dates":[d],
                     "registry":{"people":people}},"innings":[{"overs":overs}]}
        (source/f"{j}.json").write_text(json.dumps(doc))
    return source


def test_direct_training_to_match_report(tmp_path,monkeypatch):
    import gl_engine.intelligence.fantasy_shrinkage as fs
    monkeypatch.setattr(fs, 'BBL_FOLD_TRAINING_IDS_SHA256',
                        hashlib.sha256(json.dumps(['1493238']).encode()).hexdigest())
    result=train(archive(tmp_path),gender="male")
    save_json(tmp_path/"male.json",result)
    f=Fixture.model_validate(fixture())
    report=analyze_fixture(f,directory=tmp_path,n_sims=3,include_samples=True)
    assert len(report["players"])==22
    assert len(report["covariance"])==22
    assert report["predictive_validation"] is False
    assert report["model"]["archive_sha256"]==result["archive_sha256"]
    assert 'fantasy_shrinkage' not in report
    shrinkage={'version':'disha.fantasy-shrinkage.artifact.v2','status':'DEVELOPMENT_ONLY_NOT_INDEPENDENT',
               'cutoff':'2024-03-01','competition':'BBL','gender':'male','format':'T20',
               'method':'FIXED_50_PERCENT_SIMULATION_SHRINKAGE','blend':.5,
               'half_life_days':730,'population_pseudo_appearances':5,
               'scoring_scope':'ALL_BAT_RECONSTRUCTION_INDIRECT_RUN_OUT_APPROXIMATION',
               'archive_sha256':'f85f2b1031991151f0fe38ba879f46d2b63e1b0ce6929665c288752a90ae4732',
               'fold_report_sha256':'98cd0ced2b239c7dc8e1024060771032eee77c1ce298b123a45749829c6b023e',
               'training_match_ids_sha256':hashlib.sha256(json.dumps(['1493238']).encode()).hexdigest(),
               'training_match_count':1, 'training_match_ids':['1493238'],
               'fold_training_ids':['1493238'], 'players':{},
               'population':[[30.,1.,'2024-02-01','1493238'],[30.,1.,'2024-02-01','1493238']]}
    raw=json.dumps(shrinkage).encode();(tmp_path/'shrinkage.json').write_bytes(raw)
    adjusted=analyze_fixture(f,directory=tmp_path,n_sims=3,include_samples=True,competition='BBL',
        fantasy_shrinkage_path=tmp_path/'shrinkage.json',fantasy_shrinkage_sha256=hashlib.sha256(raw).hexdigest())
    assert adjusted['fantasy_shrinkage']['raw_samples_and_intervals_unchanged'] is True
    assert adjusted['fantasy_shrinkage']['calibrated_player_distributions'] is False
    assert adjusted['predictive_validation'] is False
    assert all('shrinkage_estimate' in p for p in adjusted['players'])
    assert adjusted['joint_samples']==report['joint_samples']
    assert adjusted['covariance']==report['covariance']
    for before,after in zip(report['players'],adjusted['players']):
        assert before['mean']==after['mean'] and before['variance']==after['variance']
        assert before['quantiles']==after['quantiles']
    with pytest.raises(ValueError, match='explicit male T20 BBL'):
        analyze_fixture(f, directory=tmp_path, n_sims=2, competition='IPL',
            fantasy_shrinkage_path=tmp_path/'shrinkage.json')
    with pytest.raises(ValueError, match='explicit male T20 BBL'):
        analyze_fixture(f, directory=tmp_path, n_sims=2,
            fantasy_shrinkage_path=tmp_path/'shrinkage.json')
    with pytest.raises(ValueError, match='expected SHA-256'):
        analyze_fixture(f, directory=tmp_path, n_sims=2, competition='BBL',
            fantasy_shrinkage_path=tmp_path/'shrinkage.json')
    assert (tmp_path/"reports"/"unit-fixture.json").exists()
    dispersion={'version':'disha.player-dispersion.artifact.v1',
        'status':'DEVELOPMENT_ONLY_NOT_INDEPENDENT',
        'method':'POOLED_80_PERCENT_ADDITIVE_RESIDUAL','median_bias':0.0,
        'lower_ratio':-10.0,'upper_ratio':10.0,        'minimum_width':1.0,
        'training_matches':2,'mean_forecast_unchanged':True,
        'joint_samples_reconstructed':False,'independent_confirmation':False,
        'predictive_validation':False,'source_report_sha256':'a'*64,
        'confirmation_cohort_used':False,
        'training_match_ids':['m1','m2'],'test_match_ids':['m3'],
        'training_dates':['2024-01-01','2024-02-01'],
        'test_dates':['2024-03-01'], 'training_cutoff':'2024-02-01',
        'cutoff':'2024-03-01',
        'competition':'BBL','gender':'male','format':'T20',
        'candidate_methods_evaluated':['scale','additive'],
        'method_selection_performed':True}

    raw=json.dumps(dispersion).encode();(tmp_path/'dispersion.json').write_bytes(raw)
    dispersed=analyze_fixture(f,directory=tmp_path,n_sims=3,include_samples=True,competition='BBL',
        player_dispersion_path=tmp_path/'dispersion.json',
        player_dispersion_sha256=hashlib.sha256(raw).hexdigest(),
        player_dispersion_source_sha256='a'*64)
    assert dispersed['player_dispersion']['calibrated_joint_samples'] is False
    assert all('dispersion_interval' in p for p in dispersed['players'])
    assert dispersed['joint_samples']==report['joint_samples']
    with pytest.raises(ValueError, match='expected SHA-256'):
        analyze_fixture(f,directory=tmp_path,n_sims=2,competition='BBL',
            player_dispersion_path=tmp_path/'dispersion.json')
    calibration={'version':'disha.match-distribution.artifact.v1',
        'status':'DEVELOPMENT_ONLY_NOT_INDEPENDENT','target':'team_total',
        'method':'SCALE_POOLED_80_PERCENT_RESIDUAL','median_bias':0.0,
        'lower_ratio':-1.0,'upper_ratio':1.0,'minimum_width':1.0,
        'training_matches':2,'mean_forecast_unchanged':True,
        'joint_distribution_calibrated':False,'player_joint_samples_calibrated':False,
        'independent_confirmation':False,'predictive_validation':False,
        'source_report_sha256':'a'*64,'training_match_ids':['m1','m2'],
        'test_match_ids':['m3'],'training_dates':['2024-01-01','2024-02-01'],
        'test_dates':['2024-03-01'],'training_cutoff':'2024-02-01','cutoff':'2024-03-01',
        'competition':'BBL','gender':'male','format':'T20',
        'candidate_methods_evaluated':['additive','scale']}
    raw=json.dumps(calibration).encode();(tmp_path/'calibration.json').write_bytes(raw)
    calibrated=analyze_fixture(f,directory=tmp_path,n_sims=3,include_samples=True,competition='BBL',
        match_calibration_path=tmp_path/'calibration.json',
        match_calibration_sha256=hashlib.sha256(raw).hexdigest(),
        match_calibration_source_sha256='a'*64)
    assert calibrated['match_calibration']['joint_distribution_calibrated'] is False
    assert calibrated['match_calibration']['player_joint_samples_calibrated'] is False
    assert set(calibrated['match_calibration']['intervals'])=={'team_total'}
    assert set(calibrated['match_calibration']['intervals']['team_total'])=={'A','B'}
    assert calibrated['joint_samples']==report['joint_samples']
    assert calibrated['covariance']==report['covariance']
    wicket=dict(calibration,target='wickets')
    wraw=json.dumps(wicket).encode();(tmp_path/'wickets-calibration.json').write_bytes(wraw)
    both=analyze_fixture(f,directory=tmp_path,n_sims=3,include_samples=True,competition='BBL',
        match_calibration_paths=[tmp_path/'calibration.json',tmp_path/'wickets-calibration.json'],
        match_calibration_sha256s=[hashlib.sha256(raw).hexdigest(),hashlib.sha256(wraw).hexdigest()],
        match_calibration_source_sha256s=['a'*64,'a'*64])
    assert set(both['match_calibration']['intervals'])=={'team_total','wickets'}
    assert both['match_calibration']['joint_distribution_calibrated'] is False
    assert both['match_calibration']['player_joint_samples_calibrated'] is False
    with pytest.raises(ValueError, match='expected SHA-256'):
        analyze_fixture(f,directory=tmp_path,n_sims=2,competition='BBL',
            match_calibration_path=tmp_path/'calibration.json')
    f.match_date=date(2024,3,1)
    with pytest.raises(ValueError,match="historical evaluation date"):
        analyze_fixture(f,directory=tmp_path,n_sims=2)


def test_fixture_fails_closed(tmp_path):
    assert model_status(tmp_path)["male"]["available"] is False
    f=fixture()
    f["xi_confirmed"]=False
    with pytest.raises(ValueError): Fixture.model_validate(f)
    f=fixture();f["bowling_attack_a"][0]=f["team_b"][0]["id"]
    with pytest.raises(ValueError): Fixture.model_validate(f)
    f=Fixture.model_validate(fixture())
    with pytest.raises(FileNotFoundError): analyze_fixture(f,directory=tmp_path,n_sims=2)


def test_authenticated_api_and_absent_report(tmp_path,monkeypatch):
    monkeypatch.setenv("CRICKET_INTELLIGENCE_DIR",str(tmp_path))
    monkeypatch.setenv("CRICKET_ADMIN_TOKEN","unit-secret")
    app=FastAPI();app.include_router(router);client=TestClient(app)
    assert client.get("/api/intelligence/status").json()["models"]["male"]["available"] is False
    assert client.get("/api/intelligence/report/unit-fixture").status_code==404
    assert client.post("/api/intelligence/analyze",json=fixture()).status_code==401
    assert client.post("/api/intelligence/analyze",json=fixture(),headers={"Authorization":"Bearer unit-secret"}).status_code==409



def test_automatic_identity_and_workload_execution(tmp_path):
    from gl_engine.intelligence.evidence import VERSION
    result=train(archive(tmp_path),gender="male")
    save_json(tmp_path/"male.json",result)
    f=fixture()
    ids=[p["id"] for p in f["team_a"]+f["team_b"]]
    evidence={"version":VERSION,"gender":"male","as_of":"2024-03-01","matches":3,
              "archive_sha256":"a"*64,"registry_sha256":None,
              "aliases":{p["name"].lower():[p["id"]] for p in f["team_a"]+f["team_b"]},
              "players":{pid:{"positions":[int(j==i%11) for j in range(11)],
                               "bat_innings":1,"bowl_innings":1,
                               "legal_balls":24 if i%11<5 else 0}
                         for i,pid in enumerate(ids)}}
    save_json(tmp_path/"male-evidence.json",evidence)
    for p in f["team_a"]+f["team_b"]:p.pop("id")
    f.pop("bowling_attack_a");f.pop("bowling_attack_b")
    report=analyze_fixture(Fixture.model_validate(f),directory=tmp_path,n_sims=2)
    assert report["player_ids"]==ids
    assert report["historical_evidence"]["matches"]==3
    assert report["opportunity_estimates"]["A"]["bowler_ids"]==ids[:5]
    assert report["opportunity_estimates"]["B"]["attack_source"]=="HISTORICAL_ESTIMATE"
    assert report["predictive_validation"] is False
    (tmp_path/"male-evidence.json").unlink()
    with pytest.raises(ValueError,match="evidence index required"):
        analyze_fixture(Fixture.model_validate(f),directory=tmp_path,n_sims=2)
