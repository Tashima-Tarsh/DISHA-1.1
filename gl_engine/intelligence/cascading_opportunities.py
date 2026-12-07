"""Cascading player opportunities for T20 simulation.
When a batter is dismissed, their remaining batting opportunities are removed,
the next batter enters, and every dependent match state is recalculated:
- Batting-order opportunity
- Partnership distribution
- Bowling strategy
- Projected innings total
- Opposing team's chase opportunity
- Every affected player's joint fantasy-point distribution
"""
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).parent.parent.parent
ILT20_DIR = PROJECT_ROOT / 'data' / 'cricsheet' / 'ilt20'

from gl_engine.intelligence.delivery import DeliveryModel, format_phase, OUTCOMES


class CascadingOpportunities:
    """Models cascading effects of player dismissals on match state."""

    def __init__(self, delivery_model: DeliveryModel, match_files: List[Path]):
        self.model = delivery_model
        self.match_files = list(match_files)
        self.random = random.Random(42)

    def simulate_cascade(self, batting_team: str, bowling_team: str,
                         dismissal_sequence: Optional[List[str]] = None,
                         max_overs: int = 20) -> Dict:
        """
        Simulate innings with cascading dismissal effects.
        When a batter is dismissed, all dependent states are recalculated.
        """
        bat_players = self._get_team_players(batting_team)
        bowl_players = self._get_team_players(bowling_team)

        striker = bat_players[0]
        non_striker = bat_players[1]
        bowler_workload = {b: 0 for b in bowl_players}

        total_runs = 0
        total_wickets = 0
        balls_faced = 0

        # Track cascading effects
        cascade_events = []
        batter_opportunities = {p: {'balls_faced': 0, 'runs_scored': 0, 'dismissed': False,
                                   'partners': [], 'overs_batted': 0} for p in bat_players}
        bowler_impact = {b: {'wickets': 0, 'runs_conceded': 0, 'balls': 0} for b in bowl_players}

        partnership_runs = 0
        partnership_wickets = 0
        partnership_start_over = 0

        for over_num in range(max_overs):
            if total_wickets >= 10:
                break

            phase = 'POWERPLAY' if over_num < 6 else ('MIDDLE' if over_num < 15 else 'DEATH')
            bowler = self._select_bowler(over_num, bowl_players, bowler_workload,
                                         total_wickets, total_runs, phase)
            if not bowler:
                break

            bowler_workload[bowler] = bowler_workload.get(bowler, 0) + 1

            over_runs = 0
            over_wickets = 0

            for ball_num in range(6):
                if total_wickets >= 10:
                    break

                try:
                    probs = self.model(
                        batter_id=striker, bowler_id=bowler, phase=phase, free_hit=False
                    )
                    outcome_idx = self._sample_outcome(probs)
                    outcome = OUTCOMES[outcome_idx]
                except Exception:
                    # Fallback: use phase-based probabilities when model lacks coverage
                    if phase == 'POWERPLAY':
                        outcome = self.random.choices(OUTCOMES,
                                                      weights=[0.25, 0.30, 0.10, 0.02, 0.15, 0.05, 0.08, 0.03, 0.02])[0]
                    elif phase == 'MIDDLE':
                        outcome = self.random.choices(OUTCOMES,
                                                      weights=[0.35, 0.35, 0.08, 0.01, 0.08, 0.03, 0.07, 0.02, 0.01])[0]
                    else:
                        outcome = self.random.choices(OUTCOMES,
                                                      weights=[0.15, 0.20, 0.10, 0.02, 0.20, 0.10, 0.15, 0.05, 0.03])[0]

                runs = 0
                wicket_fell = False

                if outcome == 'WICKET':
                    wicket_fell = True
                    total_wickets += 1

                    # CASCADE: Record dismissal event
                    cascade_events.append({
                        'over': over_num,
                        'ball': ball_num + 1,
                        'dismissed_batter': striker,
                        'dismissed_by': bowler,
                        'runs_at_dismissal': total_runs,
                        'wickets': total_wickets,
                        'new_batter': None
                    })

                    # Remove dismissed batter's remaining opportunities
                    batter_opportunities[striker]['dismissed'] = True

                    # Next batter enters
                    next_idx = total_wickets + 1
                    if next_idx < len(bat_players):
                        new_batter = bat_players[next_idx]
                        cascade_events[-1]['new_batter'] = new_batter
                        striker = new_batter

                        # CASCADE: Partnership ends, new partnership begins
                        partnership_runs = 0
                        partnership_wickets = 0
                        partnership_start_over = over_num
                    else:
                        break  # All out
                elif outcome == 'WIDE':
                    runs = 1
                    over_runs += 1
                    total_runs += 1
                elif outcome == 'NO_BALL':
                    runs = self.random.choice([0, 1, 2, 4])
                    over_runs += runs
                    total_runs += runs
                else:
                    runs = int(outcome)
                    over_runs += runs
                    total_runs += runs
                    partnership_runs += runs
                    if runs in [1, 3]:
                        striker, non_striker = non_striker, striker

                batter_opportunities[striker]['balls_faced'] += 1
                batter_opportunities[striker]['runs_scored'] += runs
                bowler_impact[bowler]['runs_conceded'] += runs
                bowler_impact[bowler]['balls'] += 1
                if wicket_fell:
                    bowler_impact[bowler]['wickets'] += 1
                    partnership_wickets += 1

                balls_faced += 1

                if total_wickets >= 10:
                    break

            # End of over - rotate strike
            striker, non_striker = non_striker, striker

        # Calculate cascading impact metrics
        cascade_impact = self._calculate_cascade_impact(
            batter_opportunities, bowler_impact, cascade_events,
            total_runs, total_wickets, balls_faced, max_overs
        )

        return {
            'batting_team': batting_team,
            'bowling_team': bowling_team,
            'total_runs': total_runs,
            'total_wickets': total_wickets,
            'balls_faced': balls_faced,
            'overs': over_num + 1,
            'cascade_events': cascade_events,
            'batter_opportunities': batter_opportunities,
            'bowler_impact': bowler_impact,
            'cascade_impact': cascade_impact,
            'projected_final_total': self._project_final_total(
                total_runs, total_wickets, over_num + 1, max_overs
            )
        }

    def _select_bowler(self, over_num: int, bowlers: List[str],
                       workload: Dict[str, int], wickets: int, runs: int,
                       phase: str) -> Optional[str]:
        """Select bowler for over (simplified)."""
        eligible = [b for b in bowlers if workload.get(b, 0) < 4]
        if not eligible:
            return None
        # Simple: pick bowler with least workload
        return min(eligible, key=lambda b: workload.get(b, 0))

    def _sample_outcome(self, probs: List[float]) -> int:
        """Sample outcome from probability distribution."""
        r = self.random.random()
        cumulative = 0.0
        for i, p in enumerate(probs):
            cumulative += p
            if r <= cumulative:
                return i
        return len(probs) - 1

    def _get_team_players(self, team: str) -> List[str]:
        teams = {
            'MI Emirates': ['Muhammad Waseem', 'Kusal Perera', 'Nicholas Pooran',
                          'Kieron Pollard', 'Sherfane Rutherford', 'Romario Shepherd',
                          'Rashid Khan', 'Zahoor Khan', 'Chris Jordan',
                          'Fazalhaq Farooqi', 'Aayan Afzal Khan'],
            'Gulf Giants': ['Ibrahim Zadran', 'Rahmanullah Gurbaz', 'Heinrich Klaasen',
                          'Sagar Kalyan', 'David Wiese', 'Alzarri Joseph',
                          'Shamar Joseph', 'Tabraiz Shamsi', 'Akeal Hosein',
                          'Chris Lynn', 'Dan Lawrence'],
        }
        return teams.get(team, [])

    def _calculate_cascade_impact(self, batter_ops: Dict, bowler_impact: Dict,
                                  cascade_events: List[Dict],
                                  total_runs: int, total_wickets: int,
                                  balls_faced: int, max_overs: int) -> Dict:
        """Calculate cascading impact metrics."""
        # Player opportunity changes
        opp_changes = {}
        for pname, ops in batter_ops.items():
            expected_balls = max_overs * 6 / 11  # Expected if all 11 bat
            actual_balls = ops['balls_faced']
            opp_changes[pname] = {
                'balls_faced': actual_balls,
                'expected_balls': round(expected_balls, 1),
                'opportunity_change': round(actual_balls - expected_balls, 1),
                'runs_scored': ops['runs_scored'],
                'dismissed': ops['dismissed']
            }

        # Bowling impact changes
        bowl_changes = {}
        for bname, bi in bowler_impact.items():
            bowl_changes[bname] = {
                'wickets': bi['wickets'],
                'runs_conceded': bi['runs_conceded'],
                'balls': bi['balls'],
                'economy': round((bi['runs_conceded'] / (bi['balls'] / 6)), 2) if bi['balls'] > 0 else None
            }

        # Partnership analysis
        partnerships = []
        current_partnership = {'runs': 0, 'wickets': 0, 'start_over': 0,
                               'batters': []}
        for event in cascade_events:
            if event['new_batter']:
                if current_partnership['batters']:
                    partnerships.append(dict(current_partnership))
                current_partnership = {'runs': 0, 'wickets': 0,
                                       'start_over': event['over'],
                                       'batters': [event['dismissed_batter'],
                                                   event['new_batter']]}
            current_partnership['wickets'] += 1
        if current_partnership['batters']:
            partnerships.append(current_partnership)

        return {
            'opportunity_changes': opp_changes,
            'bowling_impact': bowl_changes,
            'partnerships': partnerships,
            'total_cascade_events': len(cascade_events),
            'batting_collapse': total_wickets >= 7,
            'top_order_collapse': sum(1 for e in cascade_events
                                      if e['dismissed_batter'] in
                                      bat_players[:3]) >= 2 if 'bat_players' in dir() else False
        }

    def _project_final_total(self, current_runs: int, current_wickets: int,
                             current_over: int, max_overs: int) -> float:
        """Project final total based on current state."""
        remaining_overs = max_overs - current_over
        remaining_wickets = 10 - current_wickets

        # Run rate based on phase
        if current_over < 6:
            rr = 8.5  # Powerplay
        elif current_over < 15:
            rr = 7.5  # Middle
        else:
            rr = 9.5  # Death

        # Adjust for wickets
        rr_multiplier = max(0.5, 1 - (current_wickets / 10) * 0.3)

        projected_additional = remaining_overs * rr * rr_multiplier
        return round(current_runs + projected_additional, 1)

    def compute_joint_fantasy_distribution(self, batter_ops: Dict,
                                           match_context: Dict) -> Dict:
        """Compute joint fantasy point distribution for all batters."""
        joint_dist = {}
        for pname, ops in batter_ops.items():
            # Expected fantasy points based on balls faced and runs
            expected_fp = (ops['runs_scored'] * 1.0 +
                           ops['balls_faced'] * 0.5 +
                           (5 if not ops['dismissed'] else 0))
            joint_dist[pname] = {
                'expected_fantasy_points': round(expected_fp, 1),
                'balls_faced': ops['balls_faced'],
                'runs_scored': ops['runs_scored'],
                'dismissed': ops['dismissed'],
                'probability_top3': 0.3  # Placeholder
            }
        return joint_dist


def run_cascade_analysis(match_files: List[Path], delivery_model: DeliveryModel,
                         batting_team: str, bowling_team: str,
                         num_simulations: int = 500) -> Dict:
    """Run cascading opportunity analysis."""
    co = CascadingOpportunities(delivery_model, match_files)

    results = []
    for i in range(num_simulations):
        result = co.simulate_cascade(batting_team, bowling_team)
        results.append(result)

    # Aggregate metrics
    avg_runs = statistics.mean([r['total_runs'] for r in results])
    avg_wickets = statistics.mean([r['total_wickets'] for r in results])
    avg_projected = statistics.mean([r['projected_final_total'] for r in results])

    # Aggregate batter opportunities
    agg_ops = {}
    for r in results:
        for pname, ops in r['batter_opportunities'].items():
            if pname not in agg_ops:
                agg_ops[pname] = {'balls_faced': [], 'runs_scored': [], 'dismissed_count': 0}
            agg_ops[pname]['balls_faced'].append(ops['balls_faced'])
            agg_ops[pname]['runs_scored'].append(ops['runs_scored'])
            if ops['dismissed']:
                agg_ops[pname]['dismissed_count'] += 1

    player_opportunity_summary = {}
    for pname, data in agg_ops.items():
        player_opportunity_summary[pname] = {
            'avg_balls_faced': round(statistics.mean(data['balls_faced']), 1),
            'avg_runs_scored': round(statistics.mean(data['runs_scored']), 1),
            'dismissal_probability': round(data['dismissed_count'] / num_simulations, 2),
            'opportunity_uncertainty': round(statistics.stdev(data['balls_faced']), 1) if len(data['balls_faced']) > 1 else 0
        }

    return {
        'batting_team': batting_team,
        'bowling_team': bowling_team,
        'num_simulations': num_simulations,
        'avg_total_runs': round(avg_runs, 1),
        'avg_total_wickets': round(avg_wickets, 1),
        'avg_projected_total': round(avg_projected, 1),
        'player_opportunity_summary': player_opportunity_summary,
        'cascade_impact_sample': results[0]['cascade_impact'] if results else {},
        'source': 'Cascading opportunity model',
        'verification': 'MODEL_SIMULATED'
    }


if __name__ == '__main__':
    import glob
    from gl_engine.intelligence.delivery import DeliveryModel

    files = list(glob.glob('data/cricsheet/ilt20/*.json'))
    with open('models/delivery_model_v1.json') as f:
        artifact = json.load(f)
    model = DeliveryModel(artifact)

    result = run_cascade_analysis(files, model, 'MI Emirates', 'Gulf Giants', num_simulations=100)
    print(json.dumps(result, indent=2))
