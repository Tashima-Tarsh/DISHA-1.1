"""Trusted local research pipeline; explicit inputs, no network or match data discovery."""
import os
import re
from datetime import date
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .delivery import MODEL_FIELDS, load_model, save_json
from .evidence import load_evidence
from .population_prior import PopulationColdStart
from .coverage_preflight import preflight as coverage_preflight
import numpy as np
from .models import m01, m04
from .joint_statistics import joint_pair_report
from .player_styles import apply_styles  # handedness by player name; unknown = no keys set
from ..ball_simulator import BallByBallGenerativeSimulator

def research_match(team_a, team_b, *, delivery_model, bowling_attack_a,
                   bowling_attack_b, n_sims=100, seed=42, pitch_class="BALANCED", opportunities=None, thresholds=None, lower_thresholds=None,
                   match_format='T20', venue=None, spell_policy=None, dismissal_model=None, fielding_model=None, wicketkeeper=None, wicketkeeper_b=None, fielding_xi_a=None, fielding_xi_b=None, ledger_sink=None, cohort=None):
    if not callable(delivery_model):
        raise ValueError("A caller-supplied conditional delivery model is required")
    if n_sims < 2:
        raise ValueError("At least two scenarios required for covariance")
    for _side in (team_a, team_b):
        apply_styles([q for q in _side if isinstance(q, dict)])
    if getattr(delivery_model, 'match_format', 'T20') != match_format:
        raise ValueError('Delivery model format does not match fixture')
    if spell_policy is not None and spell_policy.data.get('format') != match_format:
        raise ValueError('Spell policy format does not match fixture')
    result = BallByBallGenerativeSimulator(seed=seed, delivery_model=delivery_model, match_format=match_format,
                                           venue=venue, spell_policy=spell_policy, dismissal_model=dismissal_model,
                                           fielding_model=fielding_model, wicketkeeper=wicketkeeper).simulate_match_samples(
        team_a, team_b, n_sims=n_sims, pitch_class=pitch_class,
        bowling_attack_a=bowling_attack_a, bowling_attack_b=bowling_attack_b,
        opportunities=opportunities, wicketkeeper_b=wicketkeeper_b,
        fielding_xi_a=fielding_xi_a, fielding_xi_b=fielding_xi_b, ledger_sink=ledger_sink)
    samples = result["samples"]
    if "team_totals" not in result:
        result["team_totals"] = {"A": [trace[0]["runs"] for trace in result.get("traces", [])],
                                 "B": [trace[1]["runs"] for trace in result.get("traces", [])]}
        result["wickets"] = {"A": [trace[0]["wickets"] for trace in result.get("traces", [])],
                             "B": [trace[1]["wickets"] for trace in result.get("traces", [])]}
    joint=joint_pair_report(result["player_ids"],samples,thresholds=thresholds,
                             lower_thresholds=lower_thresholds)
    result["joint_statistics"]=joint
    result["covariance"]=np.asarray(joint["covariance"])
    result["players"] = {
        pid: {**m01(x, np.ones(n_sims)),
              "quantiles": m04(x, [.1, .5, .9], 0)["quantiles"]}
        for pid,x in zip(result["player_ids"], samples.T)}
    return result


REPORT_VERSION = "strike-match-report-v1"


class Identity(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str | None = Field(default=None, min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    role: Literal["WK", "BAT", "AR", "BOWL"] | None = None


class Fixture(BaseModel):
    """Explicit caller-supplied fixture. team_a is the batting-first XI."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    match_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    match_date: date
    gender: Literal["male", "female"]
    format: Literal["T20", "IT20", "ODI", "T10"]
    venue: str | None = None
    source: str = Field(min_length=1, max_length=1000)
    xi_confirmed: bool = True
    batting_first_confirmed: bool = True
    xi_status: Literal["confirmed_xi", "caller_supplied_xi", "source_reported_xi"] | None = None
    playing_xi: dict[str, list[str]] | None = None
    toss: dict[str, str] | None = None
    batting_order_logits: list[list[float]] | None = None
    bowling_weights: list[list[float]] | None = None
    team_a: list[Identity] | None = Field(default=None, min_length=11, max_length=11)
    team_b: list[Identity] | None = Field(default=None, min_length=11, max_length=11)
    bowling_attack_a: list[str] | None = Field(default=None, min_length=5, max_length=11)
    bowling_attack_b: list[str] | None = Field(default=None, min_length=5, max_length=11)
    confirmed_batting_order: dict[str, list[str]] | None = None

    @model_validator(mode="after")
    def check_xi(self):
        if self.playing_xi is not None:
            if self.team_a or self.team_b or set(self.playing_xi) != {"A", "B"}:
                raise ValueError("Use either team_a/team_b or playing_xi A/B, not both")
            if not self.toss or self.toss.get("batting_first") not in ("A", "B"):
                raise ValueError("playing_xi requires toss.batting_first A or B")
            self.team_a = [Identity(id=pid, name=pid) for pid in self.playing_xi[self.toss["batting_first"]]]
            self.team_b = [Identity(id=pid, name=pid) for pid in self.playing_xi["B" if self.toss["batting_first"] == "A" else "A"]]
            self.xi_confirmed = True
            self.batting_first_confirmed = True
        if not self.xi_confirmed or not self.batting_first_confirmed:
            raise ValueError("Caller-attested XI and batting-first evidence required")
        if self.team_a is None or self.team_b is None:
            raise ValueError("Two complete playing XIs required")
        if self.playing_xi is None and self.toss and self.toss.get("batting_first") == "B":
            raise ValueError("When team_a/team_b are supplied with toss.batting_first='B', pass the batting-first XI as team_a (or use playing_xi A/B).")
        known = [p.id for p in self.team_a+self.team_b if p.id is not None]
        if len(set(known)) != len(known):
            raise ValueError("Two disjoint, unique playing XIs required")
        for attack, side in ((self.bowling_attack_a, self.team_a), (self.bowling_attack_b, self.team_b)):
            if attack is None:
                continue
            ids = {p.id for p in side}
            if len(set(attack)) != len(attack) or (None not in ids and not set(attack) <= ids):
                raise ValueError("Bowling attack must contain unique members of its XI")
        if self.confirmed_batting_order is not None:
            from .live_order import validate_confirmed_batting_order
            if not self.confirmed_batting_order or not set(self.confirmed_batting_order) <= {"A", "B"}:
                raise ValueError("confirmed_batting_order keys must be a non-empty subset of {'A', 'B'}")
            for side_key, order in self.confirmed_batting_order.items():
                side = self.team_a if side_key == "A" else self.team_b
                validate_confirmed_batting_order(order, [p.id for p in side])
        return self


def storage(directory=None):
    return Path(directory if directory is not None else os.getenv("CRICKET_INTELLIGENCE_DIR", "var/intelligence"))


def model_metadata(model):
    return {**{k: model.artifact[k] for k in MODEL_FIELDS if k in model.artifact},
            'match_format': getattr(model,'match_format','T20'),
            'contextual': model.artifact.get('contextual', False)}


def model_status(directory=None):
    result = {}
    for gender in ("male", "female"):
        try:
            model = load_model(storage(directory) / f"{gender}.json")
            if model.artifact["gender"] != gender:
                raise ValueError("Model gender mismatch")
            result[gender] = {"available": True, **model_metadata(model)}
        except FileNotFoundError:
            result[gender] = {"available": False, "status": "MODEL_NOT_TRAINED_OR_INSTALLED"}
        except (ValueError, KeyError, OSError):
            result[gender] = {"available": False, "status": "INVALID_MODEL_ARTIFACT"}
    return result


def report_path(match_id, directory=None):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", match_id):
        raise ValueError("Invalid match ID")
    return storage(directory) / "reports" / f"{match_id}.json"


def analyze_fixture(fixture: Fixture, *, directory=None, n_sims=100, seed=42, allow_population_prior=False, strict_matchday_gate=False, thresholds=None, lower_thresholds=None,
                    include_samples=False, audit_ledgers=False, persist=True,
                      phase_artifact=None, competition=None, competition_context_path=None, competition_context_sha256=None,
                      fantasy_shrinkage_path=None, fantasy_shrinkage_sha256=None,
                      player_dispersion_path=None, player_dispersion_sha256=None,
                      player_dispersion_source_sha256=None,
                      match_calibration_path=None, match_calibration_sha256=None,
                      match_calibration_source_sha256=None,
                      match_calibration_paths=None, match_calibration_sha256s=None,
                      match_calibration_source_sha256s=None, ensemble_prediction=None, ensemble_manifest_sha256=None):
    for flag in (include_samples, audit_ledgers, persist, strict_matchday_gate):
        if type(flag) is not bool:
            raise ValueError("Research output flags must be boolean")
    if type(allow_population_prior) is not bool:
        raise ValueError('Population fallback flag must be boolean')
    if not isinstance(n_sims, int) or not 2 <= n_sims <= 1000:
        raise ValueError("Scenario count must be 2-1000")
    if not isinstance(seed, int) or not 0 <= seed < 2**32:
        raise ValueError("Seed must be a nonnegative 32-bit integer")
    match_format = 'T20' if fixture.format == 'IT20' else fixture.format
    suffix = '' if match_format == 'T20' else '-'+match_format
    model = load_model(storage(directory) / f"{fixture.gender}{suffix}.json")
    if model.match_format != match_format: raise ValueError('Model format mismatch')
    if model.contextual and not fixture.venue: raise ValueError('Contextual inference requires venue')
    if model.artifact["gender"] != fixture.gender:
        raise ValueError("Model gender mismatch")
    if "as_of" in model.artifact and fixture.match_date <= date.fromisoformat(model.artifact["as_of"]):
        raise ValueError("Fixture date must follow the last historical evaluation date")
    evidence_path = storage(directory) / f"{fixture.gender}{suffix}-evidence.json"
    try:
        evidence = load_evidence(evidence_path)
    except FileNotFoundError:
        evidence = None
    auto = (any(p.id is None for p in fixture.team_a+fixture.team_b)
            or fixture.bowling_attack_a is None or fixture.bowling_attack_b is None)
    if auto and evidence is None:
        raise ValueError("Historical evidence index required for automatic identity or workload resolution")
    if evidence is not None:
        if evidence.data["gender"] != fixture.gender:
            raise ValueError("Historical evidence gender mismatch")
        if evidence.match_format != match_format: raise ValueError('Evidence format mismatch')
        evidence.require_prior(fixture.match_date)
    def resolve_side(side):
        if evidence is None:
            return [p.model_dump() for p in side]
        return [{**evidence.resolve(p.name,p.id), **({"role": p.role} if p.role else {})} for p in side]
    if fixture.playing_xi is not None:
        by_id = {pid: {"id": pid, "name": pid} for side in fixture.playing_xi.values() for pid in side}
        a = [by_id[pid] for pid in fixture.playing_xi[fixture.toss["batting_first"]]]
        b = [by_id[pid] for pid in fixture.playing_xi["B" if fixture.toss["batting_first"] == "A" else "A"]]
        if len(by_id) != 22 or any(pid not in evidence.data["players"] for pid in by_id):
            raise ValueError("Unresolved canonical player identity in playing_xi")
    else:
        a,b=resolve_side(fixture.team_a),resolve_side(fixture.team_b)
    by_id={p["id"]:p for p in a+b}
    if len(by_id)!=22:
        raise ValueError("Resolved playing XIs must contain 22 distinct identities")
    registry = getattr(evidence, "registry", None)
    if registry is not None:
        coverage = coverage_preflight(a+b, evidence=evidence, registry=registry,
                                      model=model, allow_population_prior=allow_population_prior)
        by_id = coverage["resolved_ids"]
    context_data = None
    if competition_context_path is not None:
        from .competition_context import read_context
        if evidence is None:
            raise ValueError("Competition workload requires pooled historical evidence")
        context_data = read_context(competition_context_path, expected_sha256=competition_context_sha256,
                            fixture_date=fixture.match_date, gender=fixture.gender,
                            match_format=match_format, competition=competition)
        if fixture.playing_xi is not None:
            raise ValueError("Use named team_a/team_b for automatic competition opportunities")
    opportunity = {}
    def prepare(side, supplied, key):
        context_counts = None
        batting_order_source = "HISTORICAL_ESTIMATE"
        added_rookies = []
        ids=[p["id"] for p in side]
        if supplied is not None and not set(supplied)<=set(ids):
            raise ValueError("Bowling attack must belong to its resolved XI")
        if evidence is None:
            return [by_id[pid] for pid in supplied]
        if fixture.playing_xi is not None:
            if fixture.batting_order_logits is None or fixture.bowling_weights is None:
                raise ValueError("playing_xi requires explicit batting_order_logits and bowling_weights")
            if len(fixture.batting_order_logits)!=22 or len(fixture.bowling_weights)!=22 or any(len(row)!=11 for row in fixture.batting_order_logits) or any(len(row)!=20 for row in fixture.bowling_weights):
                raise ValueError("Invalid explicit opportunity matrix shape")
            logits=fixture.batting_order_logits[0:11] if key=="A" else fixture.batting_order_logits[11:22]
            chosen_weights=fixture.bowling_weights[0:11] if key=="A" else fixture.bowling_weights[11:22]
            selected=ids
        else:
            # The scenario scheduler pairs A with attack A and B with attack B.
            logits, weights = evidence.opportunities(ids, ids)
            if context_data is not None:
                from .competition_context import opportunity_context
                logits, weights, context_counts = opportunity_context(context_data,ids,logits,weights)
            if fixture.confirmed_batting_order and key in fixture.confirmed_batting_order:
                from .live_order import apply_confirmed_batting_order
                logits = apply_confirmed_batting_order(ids, logits, fixture.confirmed_batting_order[key])
                batting_order_source = "CALLER_CONFIRMED_LIVE_ORDER"
            if supplied is None and allow_population_prior:
                from .opportunity_roles import include_unseen_role_bowlers
                role_map = {p["id"]: p.get("role") for p in side}
                selected, chosen_weights, added_rookies = include_unseen_role_bowlers(ids, role_map, weights)
            else:
                selected=supplied if supplied is not None else [pid for pid,w in zip(ids,weights) if w>0]
                chosen_weights=None
            if len(selected)<5:
                raise ValueError("Insufficient observed bowling workload: "+key)
            if supplied is None:
                if chosen_weights is None:
                    chosen_weights=[float(weights[ids.index(pid)]) for pid in selected]
            else:
                # Explicit attack remains usable even when some bowlers have no full-innings evidence.
                chosen_weights=[float(weights[ids.index(pid)]) for pid in selected]
                if not all(w>0 for w in chosen_weights):
                    chosen_weights=None
        opportunity[key]={"batting_logits":logits,"bowling_weights":chosen_weights,
                          "attack_source":"HISTORICAL_ESTIMATE" if supplied is None else "CALLER_SUPPLIED",
                          "batting_entry_sample_counts":[evidence.data["players"].get(pid,{}).get("bat_innings",0) for pid in ids],
                          "full_bowling_innings":[evidence.data["players"].get(pid,{}).get("bowl_innings",0) for pid in selected],
                          "bowler_ids":selected,
                          "batting_order_source":batting_order_source}
        if added_rookies:
            opportunity[key]["unseen_role_bowlers_included"] = added_rookies
        if context_counts is not None:
            opportunity[key]["competition_counts"] = context_counts
            opportunity[key]["competition_workload_status"] = "EXPERIMENTAL_TEN_INNINGS_POOLED_SHRINKAGE"
        return [by_id[pid] for pid in selected]
    ba=prepare(a,fixture.bowling_attack_a,"A")
    bb=prepare(b,fixture.bowling_attack_b,"B")
    preflight_report = None
    if strict_matchday_gate or fixture.confirmed_batting_order is not None:
        from .preflight_gate import enforce_matchday_preflight_gate
        preflight_report = enforce_matchday_preflight_gate(
            team_a_ids=[p["id"] for p in a],
            team_b_ids=[p["id"] for p in b],
            confirmed_batting_order=fixture.confirmed_batting_order,
            opportunity_a=opportunity.get("A"),
            opportunity_b=opportunity.get("B"),
            roles_map={p["id"]: p.get("role") for p in a + b if p.get("role")},
            fixture_date=fixture.match_date.isoformat(),
        )
    active_model = model
    if (ensemble_prediction is None)!=(ensemble_manifest_sha256 is None):
        raise ValueError("Ensemble predictions and trusted manifest digest must be paired")
    if ensemble_prediction is not None:
        if allow_population_prior or phase_artifact is not None:
            raise ValueError("Ensemble cannot silently combine with population fallback or phase adjustment")
        from .fixture_ensemble import FixtureEnsembleDelivery
        active_model=FixtureEnsembleDelivery(ensemble_prediction,fixture=fixture,
            team_a=[p["id"] for p in a],team_b=[p["id"] for p in b],manifest_sha256=ensemble_manifest_sha256)
    if allow_population_prior:
        if match_format != 'T20': raise ValueError('No validated population prior for this format')
        if evidence is None:
            raise ValueError("Historical identity evidence required for population fallback")
        active_model = PopulationColdStart(model, gender=fixture.gender, resolved_ids=by_id)
        if date.fromisoformat(active_model.prior["as_of"]) >= fixture.match_date:
            raise ValueError("Population prior must precede fixture date")
    phase_metadata = None
    shrinkage = None
    if fantasy_shrinkage_path is not None:
        from .fantasy_shrinkage import load_shrinkage
        if fixture.gender != 'male' or fixture.format != 'T20' or competition != 'BBL':
            raise ValueError('Fantasy shrinkage requires explicit male T20 BBL research')
        shrinkage = load_shrinkage(fantasy_shrinkage_path, expected_sha256=fantasy_shrinkage_sha256)
        if date.fromisoformat(shrinkage['cutoff']) >= fixture.match_date:
            raise ValueError('Fantasy shrinkage must predate fixture date')
    dispersion = None
    if player_dispersion_path is not None:
        from .player_dispersion import load as load_dispersion
        if fixture.gender != 'male' or fixture.format != 'T20' or competition != 'BBL':
            raise ValueError('Player dispersion requires explicit male T20 BBL research')
        dispersion = load_dispersion(player_dispersion_path,
            expected_sha256=player_dispersion_sha256,
            expected_source_report_sha256=player_dispersion_source_sha256,
            fixture_date=fixture.match_date)
    calibrations = []
    calibration_inputs = []
    if match_calibration_path is not None:
        calibration_inputs.append((match_calibration_path, match_calibration_sha256,
                                   match_calibration_source_sha256))
    if any(value is not None for value in (match_calibration_paths, match_calibration_sha256s,
                                           match_calibration_source_sha256s)):
        if not (isinstance(match_calibration_paths, (list, tuple))
                and isinstance(match_calibration_sha256s, (list, tuple))
                and isinstance(match_calibration_source_sha256s, (list, tuple))
                and len(match_calibration_paths) == len(match_calibration_sha256s)
                == len(match_calibration_source_sha256s) and match_calibration_paths):
            raise ValueError('Match calibration path, digest, and source lists must align')
        calibration_inputs.extend(zip(match_calibration_paths, match_calibration_sha256s,
                                      match_calibration_source_sha256s))
    if calibration_inputs:
        from .match_distribution import load as load_match_calibration
        if fixture.gender != 'male' or fixture.format != 'T20' or competition != 'BBL':
            raise ValueError('Match calibration requires explicit male T20 BBL research')
        targets = set()
        for path, digest, source_digest in calibration_inputs:
            calibration = load_match_calibration(path, expected_sha256=digest,
                expected_source_report_sha256=source_digest, fixture_date=fixture.match_date)
            if calibration['target'] in targets:
                raise ValueError('Only one artifact per calibration target allowed')
            targets.add(calibration['target'])
            calibrations.append(calibration)
    if phase_artifact is not None:
        from .phase_adjustment import PhaseAdjustedDelivery
        if allow_population_prior:
            raise ValueError("Experimental phase correction cannot be combined with population fallback")
        active_model = PhaseAdjustedDelivery(model, artifact=phase_artifact,
                            model_path=storage(directory) / f"{fixture.gender}{suffix}.json",
                            gender=fixture.gender, competition=competition, fixture_date=fixture.match_date)
        phase_metadata = active_model.metadata()
    active_model.require_coverage(list(by_id),[p["id"] for p in ba+bb])
    audited = 0
    scenario_matches = []
    def audit(record):
        nonlocal audited
        innings = record["innings"]
        if len(innings) != 2 or not all(t.get("ledger_verified") is True for t in innings):
            raise RuntimeError("Innings ledger verification failed")
        scenario_matches.append(record)
        audited += 2
    result = research_match(a,b,delivery_model=active_model,bowling_attack_a=ba,bowling_attack_b=bb,
                            n_sims=n_sims,seed=seed,opportunities=opportunity or None,thresholds=thresholds,
                            lower_thresholds=lower_thresholds,
                            match_format=match_format,venue=fixture.venue,
                            ledger_sink=audit if audit_ledgers else None)
    players=[]
    for side, xi in (("A",a),("B",b)):
        for p in xi:
            stats=result["players"][p["id"]]
            players.append({"id":p["id"],"name":p["name"],"side":side,
                            "role":p.get("role"),
                            "mean":stats["mean"],"variance":stats["variance"],
                            "quantiles":stats["quantiles"].tolist()})
    report={"schema_version":REPORT_VERSION,"status":result["status"],
            "match_id":fixture.match_id,"match_date":fixture.match_date.isoformat(),
            "gender":fixture.gender,"format":fixture.format,"source":fixture.source,
            "xi_evidence":"CALLER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED",
            "xi_status":fixture.xi_status or "caller_supplied_xi",
            "xi_confirmed":fixture.xi_confirmed,"toss":fixture.toss,
            "n_sims":n_sims,"seed":seed,"rule_version":result["rule_version"],
            "coverage":result["coverage"],"model":model_metadata(active_model if ensemble_prediction is not None else model),"players":players,
            "player_ids":result["player_ids"],"covariance":result["covariance"].tolist(),
            "covariance_method":result["joint_statistics"]["covariance_method"],
            "joint_statistics":result["joint_statistics"],
            "historical_evidence":None if evidence is None else {k:evidence.data[k] for k in ("version","as_of","matches","archive_sha256","registry_sha256")},
            "opportunity_estimates":{k:{**v,"batting_logits":v["batting_logits"].tolist()} for k,v in opportunity.items()},
            "population_fallback":active_model.metadata() if allow_population_prior else None,
            "predictive_validation":False,
            "notes":"Historical delivery evaluation is not full match or fantasy-score calibration."}
    if preflight_report is not None:
        report["preflight_gate"] = preflight_report
    if ensemble_prediction is not None:
        report["specialist_ensemble"]=active_model.metadata()
    if context_data is not None:
        from .competition_context import fixture_context_summary
        observed=fixture_context_summary(context_data,{"A":a,"B":b},fixture.venue)
        report["competition_context"]={"competition":competition,"sha256":competition_context_sha256,
            "archive_sha256":context_data["archive_sha256"],"matches":len(context_data["matches"]),
            "available_through":context_data["available_through"],"venue":observed["venue"],
            "observed_fixture_matchups":observed["matchups"],
            "observed_impact_event_count":observed["observed_impact_event_count"],
            "impact_activation_model_applied":False,
            "venue_delivery_effect_applied":False,"matchup_delivery_effect_applied":False,
            "status":context_data["status"]}
    if phase_metadata is not None:
        report["phase_adjustment"] = phase_metadata
    if audit_ledgers:
        if audited != 2*n_sims:
            raise RuntimeError("Incomplete ledger audit")
        from .match_scenarios import evaluate_match, registry as scenario_registry
        from .scenario_reporting import summarize_matches
        report["audited_innings"] = audited
        report["scenario_intelligence"] = summarize_matches(
            [evaluate_match(record, teams={"A": record["innings"][0]["batting_order"],
                                           "B": record["innings"][1]["batting_order"]})
             for record in scenario_matches],
            registry=scenario_registry())
    if include_samples:
        report["joint_samples"] = result["samples"].tolist()
        report["team_totals"] = result["team_totals"]
        report["wickets"] = result["wickets"]
        # Derive winner directly from scores rather than trusting legacy labels.
        report["winners"] = ["A" if a > b else "B" if b > a else "TIE"
                             for a,b in zip(result["team_totals"]["A"], result["team_totals"]["B"])]
    if shrinkage is not None:
        from .fantasy_shrinkage import apply_shrinkage
        calibrated = apply_shrinkage(result['samples'], result['player_ids'], shrinkage)
        for player in players:
            player['shrinkage_estimate'] = calibrated[player['id']]
        report['fantasy_shrinkage'] = {k: shrinkage[k] for k in
            ('version', 'status', 'method', 'cutoff', 'competition', 'gender', 'format',
             'archive_sha256', 'fold_report_sha256', 'training_match_ids_sha256',
             'scoring_scope', 'sha256')}
        report['fantasy_shrinkage']['raw_samples_and_intervals_unchanged'] = True
        report['fantasy_shrinkage']['calibrated_player_distributions'] = False
        report['predictive_validation'] = False
    if dispersion is not None:
        from .player_dispersion import apply as apply_dispersion
        intervals = apply_dispersion(result['samples'], result['player_ids'], dispersion)
        for player in players:
            player['dispersion_interval'] = intervals[player['id']]
        report['player_dispersion'] = {k: dispersion[k] for k in
            ('version', 'status', 'method', 'median_bias', 'lower_ratio', 'upper_ratio',
             'minimum_width', 'training_matches', 'source_report_sha256', 'sha256')}
        report['player_dispersion']['raw_samples_and_intervals_unchanged'] = True
        report['player_dispersion']['calibrated_joint_samples'] = False
        report['predictive_validation'] = False
    if calibrations:
        from .match_distribution import apply as apply_match_calibration
        calibration_report = {
            'artifacts': {}, 'intervals': {},
            'raw_samples_unchanged': True,
            'joint_distribution_calibrated': False,
            'player_joint_samples_calibrated': False,
        }
        for calibration in calibrations:
            target = calibration['target']
            raw_values = result['team_totals'] if target == 'team_total' else result['wickets']
            calibration_report['intervals'][target] = {
                side: apply_match_calibration(raw_values[side], calibration) for side in ('A', 'B')}
            calibration_report['artifacts'][target] = {k: calibration[k] for k in
                ('version', 'status', 'target', 'method', 'training_matches',
                 'source_report_sha256', 'sha256')}
        report['match_calibration'] = calibration_report
        report['predictive_validation'] = False
    if persist:
        save_json(report_path(fixture.match_id,directory),report)
    return report
