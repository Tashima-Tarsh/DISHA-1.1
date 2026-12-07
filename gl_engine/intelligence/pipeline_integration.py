"""Integrated intelligence pipeline for ILT20.
Connects all intelligence modules into a unified execution pipeline:
Fixture → Player Intelligence → Venue Intelligence → Bowling Spells →
Scenario Simulation → Cascading Opportunities → GL/SL Optimization
"""
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any

from gl_engine.intelligence.player_intelligence import PlayerIntelligence, run_player_intelligence
from gl_engine.intelligence.venue_intelligence import VenueIntelligence, run_venue_intelligence
from gl_engine.intelligence.bowling_spells import DynamicBowlingSpells, run_bowling_analysis
from gl_engine.intelligence.scenario_simulator import run_all_scenarios, SCENARIOS
from gl_engine.intelligence.cascading_opportunities import run_cascade_analysis
from gl_engine.gl_sl_optimizer import run_gl_optimization, run_sl_optimization, ContestConfig
from gl_engine.models import Player

PROJECT_ROOT = Path(__file__).parent.parent.parent
ILT20_DIR = PROJECT_ROOT / 'data' / 'cricsheet' / 'ilt20'
MODEL_PATH = PROJECT_ROOT / 'models' / 'delivery_model_v1.json'


class IntegratedIntelligencePipeline:
    """Integrated pipeline that connects all intelligence modules."""

    def __init__(self, match_id: str):
        self.match_id = match_id
        self.delivery_model = None
        self._load_delivery_model()

        self.match_files = list(ILT20_DIR.glob('*.json'))
        self.match_data = None
        self._load_match_data()

    def _load_delivery_model(self):
        if MODEL_PATH.exists():
            with open(MODEL_PATH, 'r') as f:
                artifact = json.load(f)
            from gl_engine.intelligence.delivery import DeliveryModel
            self.delivery_model = DeliveryModel(artifact)

    def _load_match_data(self):
        for mf in self.match_files:
            with open(mf, 'r') as f:
                match = json.load(f)
            if match.get('info', {}).get('match_id') == self.match_id or \
               match.get('info', {}).get('name') == self.match_id:
                self.match_data = match
                break

    def run_pre_toss_analysis(self) -> Dict:
        """Run complete pre-toss intelligence pipeline."""
        print(f"[PRE-TOSS] Starting pre-toss analysis for {self.match_id}")

        # 1. Player Intelligence
        print("[PRE-TOSS] Computing player intelligence...")
        player_profiles = run_player_intelligence(self.match_files)

        # 2. Venue Intelligence
        print("[PRE-TOSS] Computing venue intelligence...")
        venue_stats = run_venue_intelligence('Sheikh Zayed Cricket Stadium')

        # 3. Bowling Spell Analysis
        print("[PRE-TOSS] Analyzing bowling spells...")
        bowling_analysis = None
        try:
            bowling_analysis = run_bowling_analysis(self.match_files)
        except Exception as e:
            bowling_analysis = {'error': str(e)}

        # 4. Scenario Simulation
        print("[PRE-TOSS] Running scenario simulations...")
        scenario_results = run_all_scenarios(self.match_files, self.delivery_model, num_simulations=200)

        # 5. Cascading Opportunities
        print("[PRE-TOSS] Analyzing cascading opportunities...")
        cascade_results = None
        try:
            cascade_results = run_cascade_analysis(
                self.match_files, self.delivery_model,
                'MI Emirates', 'Gulf Giants', num_simulations=100
            )
        except Exception as e:
            cascade_results = {'error': str(e)}

        return {
            'phase': 'PRE_TOSS',
            'match_id': self.match_id,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'player_intelligence': player_profiles,
            'venue_intelligence': venue_stats,
            'bowling_analysis': bowling_analysis,
            'scenario_simulation': scenario_results,
            'cascade_analysis': cascade_results,
            'data_provenance': {
                'source': 'Integrated intelligence pipeline',
                'verification': 'MODEL_ESTIMATE_UNCALIBRATED',
                'components': [
                    'player_intelligence',
                    'venue_intelligence',
                    'bowling_spells',
                    'scenario_simulator',
                    'cascading_opportunities'
                ]
            }
        }

    def run_post_toss_analysis(self, toss_winner: str, toss_decision: str,
                               confirmed_xi_home: List[str], confirmed_xi_away: List[str]) -> Dict:
        """Run post-toss intelligence with confirmed XI."""
        print(f"[POST-TOSS] Starting post-toss analysis for {self.match_id}")
        print(f"[POST-TOSS] Toss: {toss_winner} elected to {toss_decision}")

        # Re-run with confirmed XI context
        pre_toss = self.run_pre_toss_analysis()

        # Update projections based on confirmed XI
        confirmed_xi = confirmed_xi_home + confirmed_xi_away

        # Filter player profiles to confirmed XI only
        confirmed_profiles = {}
        if self.match_data:
            # Get player profiles for confirmed XI only
            for pid, profile in pre_toss.get('player_intelligence', {}).items():
                if pid in confirmed_xi:
                    confirmed_profiles[pid] = profile

        # Run GL optimization with confirmed XI
        gl_result = None
        sl_result = None
        try:
            # Build Player objects for confirmed XI
            players = []
            for pid, profile in confirmed_profiles.items():
                players.append(Player(
                    id=pid,
                    name=profile.get('name', pid),
                    team=profile.get('team', 'Unknown'),
                    role=profile.get('role', 'BAT'),
                    credits=profile.get('credits', 8.5),
                    batting_style=profile.get('batting_style', 'RHB'),
                    bowling_style=profile.get('bowling_style'),
                    batting_order_projected=profile.get('batting_order_projected', 1),
                    expected_overs=profile.get('expected_overs', 0.0),
                    projected_ownership=profile.get('projected_ownership', 50.0),
                    projected_points=profile.get('estimates', {}).get('projected_points', 0.0)
                ))

            contest_config = ContestConfig(
                contest_id='ILT20_GL_001',
                entry_fee=5.0,
                contest_capacity=180000,
                filled_entries=0,
                prize_distribution=[100000, 50000, 25000, 15000, 10000],
                max_entries=1,
                credit_cap=100.0,
                role_constraints={'WK': 1, 'BAT': 3, 'AR': 1, 'BOWL': 4},
                max_players_per_team=7,
                captain_multiplier=2.0,
                vice_captain_multiplier=1.5,
                ownership_percentages={},
                captaincy_percentages={},
                vice_captaincy_percentages={},
                optimization_objective='upper_tail'
            )

            gl_result = run_gl_optimization(players, contest_config, num_lineups=1)

            # Small League with different objective
            contest_config_sl = ContestConfig(
                contest_id='ILT20_SL_001',
                entry_fee=15.0,
                contest_capacity=35000,
                filled_entries=0,
                prize_distribution=[50000, 25000, 15000, 10000, 5000],
                max_entries=1,
                credit_cap=100.0,
                role_constraints={'WK': 1, 'BAT': 3, 'AR': 1, 'BOWL': 4},
                max_players_per_team=7,
                captain_multiplier=2.0,
                vice_captain_multiplier=1.5,
                ownership_percentages={},
                captaincy_percentages={},
                vice_captaincy_percentages={},
                optimization_objective='consistency'
            )

            sl_result = run_sl_optimization(players, contest_config_sl, num_lineups=1)
        except Exception as e:
            gl_result = {'error': str(e)}
            sl_result = {'error': str(e)}

        return {
            'phase': 'POST_TOSS',
            'match_id': self.match_id,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'toss': {
                'winner': toss_winner,
                'decision': toss_decision,
                'batting_first': toss_winner if toss_decision == 'bat' else (
                    'Gulf Giants' if toss_winner == 'MI Emirates' else 'MI Emirates'
                )
            },
            'confirmed_xi': {
                'home': confirmed_xi_home,
                'away': confirmed_xi_away
            },
            'pre_toss_summary': {
                'player_count': len(pre_toss.get('player_intelligence', {})),
                'venue_analyzed': pre_toss.get('venue_intelligence', {}).get('matches_analyzed', 0),
                'scenarios_run': len(pre_toss.get('scenario_simulation', {}))
            },
            'gl_optimization': gl_result,
            'sl_optimization': sl_result,
            'data_provenance': {
                'source': 'Integrated post-toss pipeline',
                'verification': 'MODEL_ESTIMATE_UNCALIBRATED'
            }
        }


def run_full_pipeline(match_id: str,
                      toss_winner: Optional[str] = None,
                      toss_decision: Optional[str] = None,
                      confirmed_xi_home: Optional[List[str]] = None,
                      confirmed_xi_away: Optional[List[str]] = None) -> Dict:
    """Run the complete intelligence pipeline."""
    pipeline = IntegratedIntelligencePipeline(match_id)

    # Pre-toss analysis
    pre_toss = pipeline.run_pre_toss_analysis()

    # Post-toss analysis (if toss data provided)
    post_toss = None
    if toss_winner and toss_decision:
        post_toss = pipeline.run_post_toss_analysis(
            toss_winner=toss_winner,
            toss_decision=toss_decision,
            confirmed_xi_home=confirmed_xi_home or [],
            confirmed_xi_away=confirmed_xi_away or []
        )

    return {
        'pipeline_id': match_id,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'pre_toss': pre_toss,
        'post_toss': post_toss,
        'data_provenance': {
            'source': 'DISHA 1.1 Integrated Intelligence Pipeline',
            'verification': 'MODEL_ESTIMATE_UNCALIBRATED',
            'components': [
                'player_intelligence',
                'venue_intelligence',
                'bowling_spells',
                'scenario_simulator',
                'cascading_opportunities',
                'gl_optimizer',
                'sl_optimizer'
            ]
        }
    }


if __name__ == '__main__':
    result = run_full_pipeline(
        match_id='custom_ilt20_mi_emirates_vs_gulf_giants_2026',
        toss_winner='MI Emirates',
        toss_decision='bat',
        confirmed_xi_home=['Muhammad Waseem', 'Kusal Perera', 'Nicholas Pooran',
                          'Kieron Pollard', 'Sherfane Rutherford', 'Romario Shepherd',
                          'Rashid Khan', 'Zahoor Khan', 'Chris Jordan',
                          'Fazalhaq Farooqi', 'Aayan Afzal Khan'],
        confirmed_xi_away=['Ibrahim Zadran', 'Rahmanullah Gurbaz', 'Heinrich Klaasen',
                          'Sagar Kalyan', 'David Wiese', 'Alzarri Joseph',
                          'Shamar Joseph', 'Tabraiz Shamsi', 'Akeal Hosein',
                          'Chris Lynn', 'Dan Lawrence']
    )
    print(json.dumps(result, indent=2)[:5000])
    print('...')
    print(f"Pipeline completed: {result['data_provenance']}")
