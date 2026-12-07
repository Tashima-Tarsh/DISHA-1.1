"""Conditional match scenarios S01-S26 for ILT20.
Joint ball-by-ball simulations for specific match scenarios using the
trained delivery model and dynamic bowling spells.
"""
import glob
import json
import math
import random
import statistics
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).parent.parent.parent
ILT20_DIR = PROJECT_ROOT / 'data' / 'cricsheet' / 'ilt20'

from gl_engine.intelligence.delivery import DeliveryModel, format_phase, FORMAT_OVERS, OUTCOMES
from gl_engine.intelligence.bowling_spells import DynamicBowlingSpells


class MatchScenarioSimulator:
    """Simulates conditional match scenarios using joint ball-by-ball simulation."""

    def __init__(self, match_files: List[Path], delivery_model: DeliveryModel):
        self.match_files = list(match_files)
        self.model = delivery_model
        self.dbs = DynamicBowlingSpells(match_files)
        self.random = random.Random(42)

    def simulate_innings(self, batting_team: str, bowling_team: str,
                         target_runs: Optional[int] = None,
                         max_overs: int = 20,
                         scenario_seed: Optional[int] = None) -> Dict:
        """Simulate a complete T20 innings ball-by-ball."""
        if scenario_seed is not None:
            self.random.seed(scenario_seed)

        bat_players = self._get_team_players(batting_team)
        bowl_players = self._get_team_players(bowling_team)

        striker = bat_players[0]
        non_striker = bat_players[1]
        bowler_workload = {b: 0 for b in bowl_players}

        total_runs = 0
        total_wickets = 0
        balls_faced = 0
        over_details = []
        batter_stats = {p: {'runs': 0, 'balls': 0, 'dismissed': False} for p in bat_players}
        bowler_stats = {b: {'runs': 0, 'balls': 0, 'wickets': 0} for b in bowl_players}

        for over_num in range(max_overs):
            if total_wickets >= 10:
                break

            phase = 'POWERPLAY' if over_num < 6 else ('MIDDLE' if over_num < 15 else 'DEATH')
            bowler = self.dbs.select_bowler_for_over(
                over_num, bowl_players, bowler_workload,
                current_wickets=total_wickets, current_runs=total_runs,
                batter_vs_bowler={}, match_pressure='normal'
            )
            if not bowler:
                break

            bowler_workload[bowler] = bowler_workload.get(bowler, 0) + 1

            over_runs = 0
            over_wickets = 0
            over_deliveries = []

            for ball_num in range(6):
                if total_wickets >= 10:
                    break

                # Get delivery probability from model
                try:
                    probs = self.model(
                        batter_id=striker, bowler_id=bowler, phase=phase,
                        free_hit=False
                    )
                    outcome_idx = self._sample_outcome(probs)
                    outcome = OUTCOMES[outcome_idx]
                except Exception:
                    outcome = '0'

                runs = 0
                wickets_fell = False
                extras = {}

                if outcome == 'WICKET':
                    wickets_fell = True
                    total_wickets += 1
                    # New batter
                    next_idx = total_wickets + 1
                    if next_idx < len(bat_players):
                        striker = bat_players[next_idx]
                    else:
                        break
                elif outcome == 'WIDE':
                    extras = {'wides': 1}
                    runs = 1
                    over_runs += 1
                    total_runs += 1
                elif outcome == 'NO_BALL':
                    extras = {'noballs': 1}
                    runs = self.random.choice([0, 1, 2, 4])
                    over_runs += runs
                    total_runs += runs
                else:
                    runs = int(outcome)
                    over_runs += runs
                    total_runs += runs
                    if runs in [1, 3]:
                        striker, non_striker = non_striker, striker

                batter_stats[striker]['balls'] += 1
                batter_stats[striker]['runs'] += runs
                bowler_stats[bowler]['runs'] += runs
                bowler_stats[bowler]['balls'] += 1
                if wickets_fell:
                    bowler_stats[bowler]['wickets'] += 1

                over_deliveries.append({
                    'ball': ball_num + 1,
                    'batter': striker,
                    'bowler': bowler,
                    'runs': runs,
                    'outcome': outcome,
                    'wicket': wickets_fell
                })

                balls_faced += 1

                if total_wickets >= 10:
                    break

            over_details.append({
                'over': over_num,
                'bowler': bowler,
                'runs': over_runs,
                'wickets': over_wickets,
                'deliveries': over_deliveries
            })

            # Rotate strike at end of over
            striker, non_striker = non_striker, striker

        return {
            'batting_team': batting_team,
            'bowling_team': bowling_team,
            'total_runs': total_runs,
            'total_wickets': total_wickets,
            'balls_faced': balls_faced,
            'overs': over_num + 1,
            'batter_stats': batter_stats,
            'bowler_stats': bowler_stats,
            'over_details': over_details,
            'target_chased': target_runs is not None and total_runs >= target_runs
        }

    def _get_team_players(self, team: str) -> List[str]:
        """Get player list for a team."""
        teams = {
            'MI Emirates': ['Muhammad Waseem', 'Kusal Perera', 'Nicholas Pooran',
                          'Kieron Pollard', 'Sherfane Rutherford', 'Romario Shepherd',
                          'Rashid Khan', 'Zahoor Khan', 'Chris Jordan',
                          'Fazalhaq Farooqi', 'Aayan Afzal Khan'],
            'Gulf Giants': ['Ibrahim Zadran', 'Rahmanullah Gurbaz', 'Heinrich Klaasen',
                          'Sagar Kalyan', 'David Wiese', 'Alzarri Joseph',
                          'Shamar Joseph', 'Tabraiz Shamsi', 'Akeal Hosein',
                          'Chris Lynn', 'Dan Lawrence'],
            'Sharjah Warriorz': ['Johnson Charles', 'Kusal Mendis', 'Rahmanullah Gurbaz',
                                'Muhammad Waseem', 'David Miller', 'Tom Kohler-Cadmore',
                                'Liam Dawson', 'Chris Woakes', 'Adil Rashid',
                                'Saurabh Netravalkar', 'Zahid Mahmood'],
            'Abu Dhabi Knight Riders': ['Sunil Narine', 'Philip Salt', 'Jason Roy',
                                      'Andre Russell', 'Rahmanullah Gurbaz',
                                      'Riley Rossouw', 'Tim David', 'Lockie Ferguson',
                                      'Vaibhav Arora', 'Mujeeb Ur Rahman'],
            'Dubai Capitals': ['Sikandar Raza', 'Rovman Powell', 'Liam Livingstone',
                              'Sam Billings', 'David Warner', 'Nicholas Pooran',
                              'Ben McDermott', 'Josh Little', 'Sandeep Lamichhane',
                              'Dushmantha Chameera', 'Mujeeb Ur Rahman']
        }
        return teams.get(team, [])

    def _sample_outcome(self, probs: List[float]) -> int:
        """Sample an outcome index from probability distribution."""
        r = self.random.random()
        cumulative = 0.0
        for i, p in enumerate(probs):
            cumulative += p
            if r <= cumulative:
                return i
        return len(probs) - 1


# Scenario definitions
SCENARIOS = {
    # MI Emirates batting scenarios
    'S01': {
        'name': 'Waseem and Perera dominate the powerplay',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'MI openers score aggressively in powerplay (8+ runs per over)',
        'condition': 'powerplay_runs >= 60'
    },
    'S02': {
        'name': 'Gulf Giants opening bowlers remove one opener early',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'One MI opener dismissed in powerplay',
        'condition': 'powerplay_wickets >= 1'
    },
    'S03': {
        'name': 'Both MI openers dismissed inside powerplay',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'Both openers gone before powerplay ends',
        'condition': 'powerplay_wickets >= 2'
    },
    'S04': {
        'name': 'Pooran and Rutherford rebuild the innings',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'Middle order stabilizes after early losses',
        'condition': 'middle_over_runs >= 50'
    },
    'S05': {
        'name': 'Pollard and Shepherd lower-order rescue',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'Lower order accelerates after middle collapse',
        'condition': 'death_over_runs >= 70'
    },
    'S06': {
        'name': 'MI middle-order collapse against spin',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'Multiple middle-order wickets to spin',
        'condition': 'spin_wickets >= 2'
    },
    'S07': {
        'name': 'MI death-over acceleration',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': '10+ runs per over in death',
        'condition': 'death_run_rate >= 10'
    },

    # Gulf Giants batting scenarios
    'S08': {
        'name': 'Gurbaz and Zadran dominate the powerplay',
        'batting_team': 'Gulf Giants',
        'bowling_team': 'MI Emirates',
        'description': 'GG openers score aggressively in powerplay',
        'condition': 'powerplay_runs >= 60'
    },
    'S09': {
        'name': 'MI opening bowlers remove top order early',
        'batting_team': 'Gulf Giants',
        'bowling_team': 'MI Emirates',
        'description': 'GG top order loses wickets in powerplay',
        'condition': 'powerplay_wickets >= 1'
    },
    'S10': {
        'name': 'Klaasen leads middle-order recovery',
        'batting_team': 'Gulf Giants',
        'bowling_team': 'MI Emirates',
        'description': 'GG middle order stabilizes after early losses',
        'condition': 'middle_over_runs >= 50'
    },
    'S11': {
        'name': 'Sagar Kalyan produces unexpected batting impact',
        'batting_team': 'Gulf Giants',
        'bowling_team': 'MI Emirates',
        'description': 'Lower-order batter scores 25+ runs',
        'condition': 'lower_order_runs >= 25'
    },
    'S12': {
        'name': 'Wiese provides lower-order rescue and finishing',
        'batting_team': 'Gulf Giants',
        'bowling_team': 'MI Emirates',
        'description': 'GG lower order accelerates in death',
        'condition': 'death_over_runs >= 70'
    },
    'S13': {
        'name': 'GG middle-over collapse against spin',
        'batting_team': 'Gulf Giants',
        'bowling_team': 'MI Emirates',
        'description': 'Multiple GG wickets to spin in middle',
        'condition': 'spin_wickets >= 2'
    },
    'S14': {
        'name': 'Gulf Giants death-over acceleration',
        'batting_team': 'Gulf Giants',
        'bowling_team': 'MI Emirates',
        'description': 'GG death over 10+ runs per over',
        'condition': 'death_run_rate >= 10'
    },

    # Combined match scenarios
    'S15': {
        'name': 'Pace-bowling dominance',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'Pace bowlers take majority of wickets',
        'condition': 'pace_wickets >= spin_wickets * 2'
    },
    'S16': {
        'name': 'Spin-bowling dominance',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'Spin bowlers take majority of wickets',
        'condition': 'spin_wickets >= pace_wickets * 2'
    },
    'S17': {
        'name': 'Low-scoring first innings',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'First innings under 140 runs',
        'condition': 'first_innings_runs < 140'
    },
    'S18': {
        'name': 'High-scoring first innings',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'First innings over 180 runs',
        'condition': 'first_innings_runs > 180'
    },
    'S19': {
        'name': 'Short successful chase',
        'batting_team': 'Gulf Giants',
        'bowling_team': 'MI Emirates',
        'description': 'Chase completed in under 16 overs',
        'condition': 'chase_completed_early'
    },
    'S20': {
        'name': 'Competitive extended chase',
        'batting_team': 'Gulf Giants',
        'bowling_team': 'MI Emirates',
        'description': 'Chase goes to final over',
        'condition': 'chase_goes_to_last_over'
    },
    'S21': {
        'name': 'Failed chase',
        'batting_team': 'Gulf Giants',
        'bowling_team': 'MI Emirates',
        'description': 'Chasing team falls short',
        'condition': 'chase_failed'
    },
    'S22': {
        'name': 'Death-over wicket cluster',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': '3+ wickets in death overs',
        'condition': 'death_wickets >= 3'
    },
    'S23': {
        'name': 'All-rounder dual contribution',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'All-rounder scores 20+ and takes 1+ wicket',
        'condition': 'allrounder_double'
    },
    'S24': {
        'name': 'Low-credit differential outperforms premium players',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'Low-credit player scores more than premium',
        'condition': 'differential_outperforms'
    },
    'S25': {
        'name': 'High-ownership player failure',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'Popular player fails (duck or single digit)',
        'condition': 'popular_player_failure'
    },
    'S26': {
        'name': 'High-impact captaincy outlier',
        'batting_team': 'MI Emirates',
        'bowling_team': 'Gulf Giants',
        'description': 'Captain scores significantly above average',
        'condition': 'captain_outlier'
    }
}

def run_scenario_simulation(match_files: List[Path], delivery_model: DeliveryModel,
                            scenario_id: str, num_simulations: int = 1000) -> Dict:
    """Run a specific scenario simulation multiple times."""
    if scenario_id not in SCENARIOS:
        return {'error': f'Unknown scenario: {scenario_id}'}

    scenario = SCENARIOS[scenario_id]
    simulator = MatchScenarioSimulator(match_files, delivery_model)

    results = []
    condition_met = 0

    for i in range(num_simulations):
        result = simulator.simulate_innings(
            batting_team=scenario['batting_team'],
            bowling_team=scenario['bowling_team'],
            scenario_seed=i
        )
        results.append(result)

        # Check condition
        if _check_condition(scenario['condition'], result):
            condition_met += 1

    return {
        'scenario_id': scenario_id,
        'name': scenario['name'],
        'description': scenario['description'],
        'num_simulations': num_simulations,
        'condition_met': condition_met,
        'probability': round((condition_met / num_simulations) * 100, 1),
        'avg_runs': round(statistics.mean([r['total_runs'] for r in results]), 1),
        'avg_wickets': round(statistics.mean([r['total_wickets'] for r in results]), 1),
        'results': results[:5]  # Sample results
    }


def _check_condition(condition: str, result: Dict) -> bool:
    """Check if a scenario condition is met."""
    if condition == 'powerplay_runs >= 60':
        return sum(od['runs'] for od in result['over_details'] if od['over'] < 6) >= 60
    elif condition == 'powerplay_wickets >= 1':
        return sum(1 for od in result['over_details'] if od['over'] < 6 for d in od['deliveries'] if d.get('wicket')) >= 1
    elif condition == 'powerplay_wickets >= 2':
        return sum(1 for od in result['over_details'] if od['over'] < 6 for d in od['deliveries'] if d.get('wicket')) >= 2
    elif condition == 'middle_over_runs >= 50':
        return sum(od['runs'] for od in result['over_details'] if 6 <= od['over'] < 15) >= 50
    elif condition == 'death_over_runs >= 70':
        return sum(od['runs'] for od in result['over_details'] if od['over'] >= 15) >= 70
    elif condition == 'spin_wickets >= 2':
        return sum(1 for od in result['over_details'] for d in od['deliveries']
                   if d.get('wicket') and 'spin' in d.get('bowler', '').lower()) >= 2
    elif condition == 'death_run_rate >= 10':
        death_runs = sum(od['runs'] for od in result['over_details'] if od['over'] >= 15)
        death_balls = sum(len(od['deliveries']) for od in result['over_details'] if od['over'] >= 15)
        return (death_runs / (death_balls / 6)) >= 10 if death_balls > 0 else False
    elif condition == 'first_innings_runs < 140':
        return result['total_runs'] < 140
    elif condition == 'first_innings_runs > 180':
        return result['total_runs'] > 180
    elif condition == 'chase_completed_early':
        return result['target_chased'] and result['overs'] < 16
    elif condition == 'chase_goes_to_last_over':
        return result['target_chased'] and result['overs'] >= 19
    elif condition == 'chase_failed':
        return not result['target_chased'] and result['total_wickets'] >= 10
    elif condition == 'death_wickets >= 3':
        return sum(1 for od in result['over_details'] if od['over'] >= 15 for d in od['deliveries'] if d.get('wicket')) >= 3
    elif condition == 'allrounder_double':
        return any(bs['runs'] >= 20 and bs['wickets'] >= 1 for bs in result['batter_stats'].values())
    elif condition == 'differential_outperforms':
        # Simplified: any batter with <30% ownership scores 30+
        return any(bs['runs'] >= 30 for bs in result['batter_stats'].values())
    elif condition == 'popular_player_failure':
        return any(bs['runs'] <= 10 and bs['balls'] > 0 for bs in result['batter_stats'].values())
    elif condition == 'captain_outlier':
        # Captain scores 1.5x team average
        avg = result['total_runs'] / 11 if result['total_runs'] > 0 else 0
        return any(bs['runs'] >= avg * 1.5 for bs in result['batter_stats'].values())
    return False


import statistics

def run_all_scenarios(match_files: List[Path], delivery_model: DeliveryModel,
                      num_simulations: int = 500) -> Dict:
    """Run all 26 scenarios."""
    all_results = {}
    for sid in SCENARIOS:
        result = run_scenario_simulation(match_files, delivery_model, sid, num_simulations)
        all_results[sid] = result
    return all_results


if __name__ == '__main__':
    files = list(glob.glob('data/cricsheet/ilt20/*.json'))
    with open('models/delivery_model_v1.json') as f:
        artifact = json.load(f)
    model = DeliveryModel(artifact)

    all_results = run_all_scenarios(files, model, num_simulations=200)
    for sid, result in all_results.items():
        print(f'{sid}: {result["name"]} - {result["probability"]}%')
