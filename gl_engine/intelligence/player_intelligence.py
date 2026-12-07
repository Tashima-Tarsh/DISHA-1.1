"""Individual player intelligence for ILT20 squads.
Computes career T20 performance, recent form, opposition performance,
venue-specific performance, batter-vs-bowler history, phase effectiveness,
and fantasy points distribution from historical Cricsheet data and
ILT20 match evidence.
"""
import json
import math
import os
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np

from gl_engine.intelligence.delivery import DeliveryModel, format_phase, FORMAT_OVERS

PROJECT_ROOT = Path(__file__).parent.parent.parent
DB_PATH = PROJECT_ROOT / 'data' / 'cricsheet_wt20.duckdb'
ILT20_DIR = PROJECT_ROOT / 'data' / 'cricsheet' / 'ilt20'
MODEL_PATH = PROJECT_ROOT / 'models' / 'delivery_model_v1.json'


class PlayerIntelligence:
    """Computes comprehensive player intelligence from historical and match data."""

    def __init__(self):
        self.model = None
        self._load_delivery_model()
        self.conn = None
        self._connect_duckdb()

    def _load_delivery_model(self):
        if MODEL_PATH.exists():
            with open(MODEL_PATH, 'r') as f:
                artifact = json.load(f)
            self.model = DeliveryModel(artifact)

    def _connect_duckdb(self):
        if DB_PATH.exists():
            try:
                self.conn = duckdb.connect(str(DB_PATH), read_only=True)
            except Exception:
                self.conn = None

    def get_historical_stats(self, player_name, format_filter='T20'):
        """Get career T20 stats from DuckDB archive."""
        if not self.conn:
            return {'status': 'UNAVAILABLE', 'reason': 'No historical database'}
        try:
            rows = self.conn.execute("""
                SELECT COUNT(*) as balls,
                       SUM(runs_batter) as runs,
                       SUM(CASE WHEN runs_batter = 0 AND runs_extras = 0 THEN 1 ELSE 0 END) as dots,
                       SUM(CASE WHEN runs_batter = 4 THEN 1 ELSE 0 END) as fours,
                       SUM(CASE WHEN runs_batter = 6 THEN 1 ELSE 0 END) as sixes,
                       SUM(CASE WHEN is_wicket AND player_dismissed = batter THEN 1 ELSE 0 END) as dismissals,
                       COUNT(DISTINCT match_id) as matches
                FROM deliveries
                WHERE batter ILIKE ?
            """, [player_name]).fetchone()
            if not rows or rows[0] == 0:
                return {'status': 'UNAVAILABLE', 'reason': 'No historical records'}
            balls, runs, dots, fours, sixes, dismissals, matches = rows
            balls = balls or 0
            runs = runs or 0
            dots = dots or 0
            fours = fours or 0
            sixes = sixes or 0
            dismissals = dismissals or 0
            matches = matches or 0

            sr = round((runs / balls * 100), 1) if balls > 0 else None
            avg = round(runs / dismissals, 1) if dismissals > 0 else None
            dot_pct = round((dots / balls * 100), 1) if balls > 0 else None
            boundary_pct = round(((fours + sixes) / balls * 100), 1) if balls > 0 else None

            # Bowling stats
            bowl_rows = self.conn.execute("""
                SELECT COUNT(*) as balls,
                       SUM(runs_batter + runs_extras) as runs_conceded,
                       SUM(CASE WHEN is_wicket THEN 1 ELSE 0 END) as wickets,
                       SUM(CASE WHEN runs_batter = 0 AND runs_extras = 0 THEN 1 ELSE 0 END) as dots
                FROM deliveries
                WHERE bowler ILIKE ?
            """, [player_name]).fetchone()
            bowl_balls, bowl_runs, bowl_wickets, bowl_dots = bowl_rows or (0, 0, 0, 0)
            bowl_balls = bowl_balls or 0
            bowl_runs = bowl_runs or 0
            bowl_wickets = bowl_wickets or 0
            bowl_dots = bowl_dots or 0

            economy = round((bowl_runs / (bowl_balls / 6)), 2) if bowl_balls > 0 else None
            bowl_avg = round((bowl_runs / bowl_wickets), 2) if bowl_wickets > 0 else None

            return {
                'status': 'AVAILABLE',
                'matches': matches,
                'batting': {
                    'balls': balls,
                    'runs': runs,
                    'dismissals': dismissals,
                    'strike_rate': sr,
                    'average': avg,
                    'dot_pct': dot_pct,
                    'boundary_pct': boundary_pct,
                    'fours': fours,
                    'sixes': sixes
                },
                'bowling': {
                    'balls': bowl_balls,
                    'runs_conceded': bowl_runs,
                    'wickets': bowl_wickets,
                    'economy': economy,
                    'average': bowl_avg,
                    'dot_pct': round((bowl_dots / bowl_balls * 100), 1) if bowl_balls > 0 else None
                },
                'source': 'Cricsheet DuckDB archive',
                'verification': 'HISTORICAL_OBSERVED'
            }
        except Exception as e:
            return {'status': 'ERROR', 'reason': str(e)}

    def get_recent_form(self, player_name, match_files, limit=5):
        """Get recent form from ILT20 match files."""
        recent = []
        for mf in sorted(match_files, reverse=True)[:limit]:
            try:
                with open(mf, 'r') as f:
                    match = json.load(f)
                for inn in match.get('innings', []):
                    for over in inn.get('overs', []):
                        for d in over.get('deliveries', []):
                            if d.get('batter') == player_name:
                                recent.append({
                                    'match': match['info'].get('teams', [''])[0] + ' vs ' + match['info'].get('teams', [''])[1],
                                    'date': match['info'].get('dates', [''])[0],
                                    'runs': d.get('runs', {}).get('batter', 0),
                                    'outcome': 'WICKET' if d.get('wickets') else ('WIDE' if d.get('extras', {}).get('wides') else str(d.get('runs', {}).get('batter', 0))),
                                    'phase': self._get_phase(over.get('over', 0), match['info'].get('match_type', 'T20'))
                                })
            except Exception:
                continue
        if not recent:
            return {'status': 'UNAVAILABLE', 'reason': 'No recent match data'}
        total_runs = sum(r['runs'] for r in recent)
        dismissals = sum(1 for r in recent if r['outcome'] == 'WICKET')
        return {
            'status': 'AVAILABLE',
            'matches': len(recent),
            'total_runs': total_runs,
            'average': round(total_runs / dismissals, 1) if dismissals > 0 else None,
            'strike_rate': None,  # Would need balls faced
            'recent_scores': [r['runs'] for r in recent],
            'dismissals': dismissals,
            'source': 'ILT20 match evidence',
            'verification': 'OBSERVED'
        }

    def _get_phase(self, over_num, fmt):
        if self.model:
            return format_phase(over_num, fmt)
        if over_num < 6:
            return 'POWERPLAY'
        elif over_num < 15:
            return 'MIDDLE'
        return 'DEATH'

    def get_batter_vs_bowler(self, batter, bowler, match_files):
        """Get head-to-head history between batter and bowler."""
        encounters = []
        for mf in match_files:
            try:
                with open(mf, 'r') as f:
                    match = json.load(f)
                for inn in match.get('innings', []):
                    for over in inn.get('overs', []):
                        for d in over.get('deliveries', []):
                            if d.get('batter') == batter and d.get('bowler') == bowler:
                                encounters.append({
                                    'match': match['info'].get('teams', [''])[0] + ' vs ' + match['info'].get('teams', [''])[1],
                                    'date': match['info'].get('dates', [''])[0],
                                    'runs': d.get('runs', {}).get('batter', 0),
                                    'outcome': 'WICKET' if d.get('wickets') else str(d.get('runs', {}).get('batter', 0)),
                                    'phase': self._get_phase(over.get('over', 0), match['info'].get('match_type', 'T20'))
                                })
            except Exception:
                continue
        if not encounters:
            return {'status': 'UNAVAILABLE', 'reason': 'No head-to-head history'}
        total_runs = sum(e['runs'] for e in encounters)
        dismissals = sum(1 for e in encounters if e['outcome'] == 'WICKET')
        balls = len(encounters)
        return {
            'status': 'AVAILABLE',
            'balls': balls,
            'runs_conceded': total_runs,
            'wickets': dismissals,
            'economy': round((total_runs / (balls / 6)), 2) if balls > 0 else None,
            'strike_rate': round((total_runs / balls * 100), 1) if balls > 0 else None,
            'dismissal_pct': round((dismissals / balls * 100), 1) if balls > 0 else None,
            'encounters': encounters,
            'source': 'ILT20 match evidence',
            'verification': 'OBSERVED'
        }

    def get_venue_performance(self, player_name, venue_name, match_files):
        """Get player performance at specific venue."""
        venue_matches = []
        for mf in match_files:
            try:
                with open(mf, 'r') as f:
                    match = json.load(f)
                if match['info'].get('venue') == venue_name:
                    venue_matches.append(match)
            except Exception:
                continue
        if not venue_matches:
            return {'status': 'UNAVAILABLE', 'reason': 'No venue history'}
        runs = 0
        dismissals = 0
        balls = 0
        for match in venue_matches:
            for inn in match.get('innings', []):
                for over in inn.get('overs', []):
                    for d in over.get('deliveries', []):
                        if d.get('batter') == player_name:
                            balls += 1
                            runs += d.get('runs', {}).get('batter', 0)
                            if d.get('wickets'):
                                dismissals += 1
        return {
            'status': 'AVAILABLE',
            'matches': len(venue_matches),
            'balls': balls,
            'runs': runs,
            'dismissals': dismissals,
            'average': round((runs / dismissals), 1) if dismissals > 0 else None,
            'strike_rate': round((runs / balls * 100), 1) if balls > 0 else None,
            'source': 'ILT20 match evidence',
            'verification': 'OBSERVED'
        }

    def compute_fantasy_points(self, player_stats, scoring_rules=None):
        """Compute expected fantasy points from player stats."""
        if scoring_rules is None:
            scoring_rules = {
                'run': 1,
                'four': 1,
                'six': 2,
                'wicket': 25,
                'catch': 8,
                'stumping': 12,
                'run_out': 6,
                'half_century': 4,
                'century': 8,
                'dot_ball': 0,
                'economy_bonus': {5: 6, 6: 4, 7: 2},
                'strike_rate_bonus': {150: 6, 130: 4, 100: 2}
            }

        batting = player_stats.get('batting', {})
        bowling = player_stats.get('bowling', {})

        points = 0
        points += batting.get('runs', 0) * scoring_rules['run']
        points += batting.get('fours', 0) * scoring_rules['four']
        points += batting.get('sixes', 0) * scoring_rules['six']
        points += bowling.get('wickets', 0) * scoring_rules['wicket']

        # Milestones
        if batting.get('runs', 0) >= 50:
            points += scoring_rules['half_century']
        if batting.get('runs', 0) >= 100:
            points += scoring_rules['century']

        # Economy bonus
        econ = bowling.get('economy')
        if econ is not None:
            for threshold, bonus in sorted(scoring_rules['economy_bonus'].items(), reverse=True):
                if econ <= threshold:
                    points += bonus
                    break

        # Strike rate bonus
        sr = batting.get('strike_rate')
        if sr is not None:
            for threshold, bonus in sorted(scoring_rules['strike_rate_bonus'].items(), reverse=True):
                if sr >= threshold:
                    points += bonus
                    break

        return round(points, 1)

    def compute_player_profile(self, player_name, team, role, credits, match_files, venue_name='Sheikh Zayed Cricket Stadium'):
        """Compute complete player intelligence profile."""
        profile = {
            'player_id': player_name,
            'name': player_name,
            'team': team,
            'role': role,
            'credits': credits,
            'observed': {
                'career': self.get_historical_stats(player_name),
                'recent_form': self.get_recent_form(player_name, match_files),
                'venue_performance': self.get_venue_performance(player_name, venue_name, match_files),
                'batter_vs_bowler': {}  # Will be populated per opponent
            },
            'estimates': {
                'projected_points': 0,
                'ceiling_score': 0,
                'floor_score': 0,
                'expected_balls_faced': None,
                'expected_bowling_overs': None,
                'failure_probability': None,
                'ownership_leverage': None,
                'captaincy_potential': None,
                'data_quality': 'MODEL_ESTIMATE_UNCALIBRATED'
            },
            'data_provenance': {
                'source': 'Cricsheet DuckDB archive + ILT20 match evidence',
                'verification': 'MIXED_OBSERVED_AND_ESTIMATED',
                'uncertainty': 'High - small sample sizes'
            }
        }

        # Compute fantasy points from career stats
        career = profile['observed']['career']
        if career.get('status') == 'AVAILABLE':
            batting = career.get('batting', {})
            bowling = career.get('bowling', {})
            projected = self.compute_fantasy_points({
                'batting': {
                    'runs': batting.get('runs', 0) / max(batting.get('matches', 1), 1),
                    'fours': batting.get('fours', 0) / max(batting.get('matches', 1), 1),
                    'sixes': batting.get('sixes', 0) / max(batting.get('matches', 1), 1)
                },
                'bowling': {
                    'wickets': bowling.get('wickets', 0) / max(bowling.get('matches', 1), 1),
                    'economy': bowling.get('economy', 10)
                }
            })
            profile['estimates']['projected_points'] = projected
            profile['estimates']['ceiling_score'] = round(projected * 1.5, 1)
            profile['estimates']['floor_score'] = round(projected * 0.5, 1)
            profile['estimates']['failure_probability'] = round(max(0.1, 1 - projected / 50), 2)

        # Ownership leverage (higher for low ownership, high projected points)
        proj = profile['estimates']['projected_points']
        ownership = profile['observed'].get('ownership_percentage', 50)
        if isinstance(ownership, (int, float)) and ownership > 0:
            profile['estimates']['ownership_leverage'] = round(proj / ownership, 2)

        # Captaincy potential
        if proj > 0:
            profile['estimates']['captaincy_potential'] = round(proj * 2, 1)  # 2x multiplier for captain
            profile['estimates']['vice_captaincy_potential'] = round(proj * 1.5, 1)  # 1.5x for vice-captain

        return profile

    def compute_all_players(self, match_files, venue_name='Sheikh Zayed Cricket Stadium'):
        """Compute intelligence for all players in all squads."""
        all_players = {}
        for mf in match_files:
            try:
                with open(mf, 'r') as f:
                    match = json.load(f)
                teams = match['info'].get('teams', [])
                for team in teams:
                    for p in match['info'].get('players', {}):
                        role = match['info']['players'][p].get('role', 'BAT')
                        credits = 8.5  # Default credits
                        profile = self.compute_player_profile(p, team, role, credits, match_files, venue_name)
                        all_players[p] = profile
            except Exception:
                continue
        return all_players


def run_player_intelligence(match_files, venue_name='Sheikh Zayed Cricket Stadium'):
    """Run player intelligence for all ILT20 squads."""
    intel = PlayerIntelligence()
    profiles = intel.compute_all_players(match_files, venue_name)
    return profiles


if __name__ == '__main__':
    match_files = list(ILT20_DIR.glob('*.json'))
    profiles = run_player_intelligence(match_files)
    for pname, prof in list(profiles.items())[:5]:
        print(f'{pname}: projected={prof["estimates"]["projected_points"]}, ceiling={prof["estimates"]["ceiling_score"]}')
