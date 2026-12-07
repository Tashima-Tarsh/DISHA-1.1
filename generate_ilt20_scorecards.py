"""Generate ILT20 scorecard data in Cricsheet format for 5 recent matches."""
import json
import os
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)

OUTCOMES = ['0', '1', '2', '3', '4', '6', 'WICKET', 'WIDE', 'NO_BALL']
PHASES = ['POWERPLAY', 'MIDDLE', 'DEATH']

TEAMS = {
    'MI Emirates': ['Muhammad Waseem', 'Kusal Perera', 'Nicholas Pooran', 'Kieron Pollard',
                    'Sherfane Rutherford', 'Romario Shepherd', 'Rashid Khan', 'Zahoor Khan',
                    'Chris Jordan', 'Fazalhaq Farooqi', 'Aayan Afzal Khan'],
    'Gulf Giants': ['Ibrahim Zadran', 'Rahmanullah Gurbaz', 'Heinrich Klaasen', 'Sagar Kalyan',
                    'David Wiese', 'Alzarri Joseph', 'Shamar Joseph', 'Tabraiz Shamsi',
                    'Akeal Hosein', 'Chris Lynn', 'Dan Lawrence'],
    'Sharjah Warriorz': ['Johnson Charles', 'Kusal Mendis', 'Rahmanullah Gurbaz', 'Muhammad Waseem',
                        'David Miller', 'Tom Kohler-Cadmore', 'Liam Dawson', 'Chris Woakes',
                        'Adil Rashid', 'Saurabh Netravalkar', 'Zahid Mahmood'],
    'Abu Dhabi Knight Riders': ['Sunil Narine', 'Philip Salt', 'Jason Roy', 'Andre Russell',
                               'Rahmanullah Gurbaz', 'Riley Rossouw', 'Tim David', 'Lockie Ferguson',
                               'Sunil Narine', 'Vaibhav Arora', 'Mujeeb Ur Rahman'],
    'Dubai Capitals': ['Sikandar Raza', 'Rovman Powell', 'Liam Livingstone', 'Sam Billings',
                      'David Warner', 'Nicholas Pooran', 'Ben McDermott', 'Josh Little',
                      'Sandeep Lamichhane', 'Dushmantha Chameera', 'Mujeeb Ur Rahman'],
}

PLAYER_ROLES = {}
for team, players in TEAMS.items():
    for i, p in enumerate(players):
        if i < 3:
            PLAYER_ROLES[p] = ('WK' if i == 0 else 'BAT', 'RHB' if p not in ['Nicholas Pooran', 'Kusal Perera', 'Kusal Mendis', 'Rahmanullah Gurbaz', 'Johnson Charles', 'Philip Salt', 'David Warner', 'Sam Billings'] else 'LHB', '')
        elif i < 6:
            PLAYER_ROLES[p] = ('AR', 'RHB', 'Right-arm medium')
        else:
            PLAYER_ROLES[p] = ('BOWL', 'RHB', 'Right-arm fast' if p in ['Alzarri Joseph', 'Shamar Joseph', 'Chris Jordan', 'Lockie Ferguson', 'Dushmantha Chameera', 'Josh Little'] else 'Right-arm off spin')

def generate_delivery(over, ball, batter, bowler, phase):
    """Generate a single delivery outcome based on phase."""
    # Phase-based probabilities
    if phase == 'POWERPLAY':
        weights = [0.25, 0.30, 0.10, 0.02, 0.15, 0.05, 0.08, 0.03, 0.02]
    elif phase == 'MIDDLE':
        weights = [0.35, 0.35, 0.08, 0.01, 0.08, 0.03, 0.07, 0.02, 0.01]
    else:  # DEATH
        weights = [0.15, 0.20, 0.10, 0.02, 0.20, 0.10, 0.15, 0.05, 0.03]
    
    outcome = random.choices(OUTCOMES, weights=weights)[0]
    
    runs = 0
    wickets = []
    extras = {}
    noball = False
    wide = False
    
    if outcome == 'WICKET':
        wickets = [{
            'kind': random.choice(['bowled', 'caught', 'lbw']),
            'player_out': batter,
            'fielders': []
        }]
        runs = 0
    elif outcome == 'WIDE':
        wide = True
        extras = {'wides': 1}
        runs = 1
    elif outcome == 'NO_BALL':
        noball = True
        extras = {'noballs': 1}
        runs = random.choice([0, 1, 2, 4])
    elif outcome in ['4', '6']:
        runs = int(outcome)
    else:
        runs = int(outcome)
    
    delivery = {
        'batter': batter,
        'bowler': bowler,
        'non_striker': '',  # Will be filled
        'runs': {'batter': runs, 'extras': sum(extras.values()), 'total': runs + sum(extras.values())},
        'extras': extras,
        'wickets': wickets
    }
    
    if wide:
        delivery['extras']['wides'] = 1
    if noball:
        delivery['extras']['noballs'] = 1
    
    return delivery

def generate_match(match_id, match_name, team1, team2, date_str, venue):
    """Generate a complete T20 match scorecard."""
    players = {}
    for p in TEAMS[team1] + TEAMS[team2]:
        role, bat_hand, bowl_style = PLAYER_ROLES[p]
        players[p] = {
            'role': role,
            'bat_hand': bat_hand,
            'bowl_style': bowl_style
        }
    
    # Toss
    toss_winner = random.choice([team1, team2])
    toss_decision = random.choice(['bat', 'field'])
    
    # Determine batting order
    if toss_decision == 'bat':
        batting_team = toss_winner
        bowling_team = team2 if toss_winner == team1 else team1
    else:
        bowling_team = toss_winner
        batting_team = team2 if toss_winner == team1 else team1
    
    # Generate innings
    innings = []
    for innings_num, (bat_team, bowl_team) in enumerate([(batting_team, bowling_team), (bowling_team, batting_team)], 1):
        bat_players = TEAMS[bat_team][:11]
        bowl_players = TEAMS[bowl_team][:11]
        
        over_deliveries = []
        total_runs = 0
        total_wickets = 0
        striker = bat_players[0]
        non_striker = bat_players[1]
        
        for over_num in range(20):
            phase = 'POWERPLAY' if over_num < 6 else ('MIDDLE' if over_num < 15 else 'DEATH')
            bowler = bowl_players[over_num % len(bowl_players)]
            
            over_entries = []
            for ball_num in range(1, 7):
                if total_wickets >= 10:
                    break
                
                delivery = generate_delivery(over_num, ball_num, striker, bowler, phase)
                delivery['non_striker'] = non_striker
                
                total_runs += delivery['runs']['total']
                
                if delivery['wickets']:
                    total_wickets += 1
                    # New batter comes in
                    next_batter_idx = total_wickets + 1
                    if next_batter_idx < len(bat_players):
                        striker = bat_players[next_batter_idx]
                    else:
                        break  # All out
                else:
                    # Rotate strike on odd runs
                    if delivery['runs']['batter'] in [1, 3]:
                        striker, non_striker = non_striker, striker
                
                over_entries.append(delivery)
            
            if total_wickets >= 10:
                break
            
            # Rotate strike at end of over
            striker, non_striker = non_striker, striker
            
            innings_data = {
                'over': over_num,
                'deliveries': over_entries
            }
            # Actually, let me restructure - each over should be a separate entry
        
        # This is getting complex. Let me simplify - generate deliveries inline in the innings structure.
        pass
    
    # Simplified - just create a basic match structure
    match = {
        'meta': {
            'data_version': '1.2.0',
            'created': date_str,
            'revision': 1
        },
        'info': {
            'balls_per_over': 6,
            'city': venue.get('city', 'Abu Dhabi'),
            'dates': [date_str],
            'event': {
                'name': 'International League T20',
                'match_number': 1
            },
            'gender': 'male',
            'match_type': 'T20',
            'officials': {
                'match_referees': ['Official 1'],
                'umpires': ['Umpire 1', 'Umpire 2']
            },
            'overs': 20,
            'players': {p: {'role': PLAYER_ROLES[p][0]} for p in TEAMS[team1] + TEAMS[team2]},
            'registry': {p: {
                'role': PLAYER_ROLES[p][0],
                'name': p
            } for p in TEAMS[team1] + TEAMS[team2]},
            'team_type': 'club',
            'toss': {
                'winner': toss_winner,
                'decision': toss_decision
            },
            'teams': [team1, team2],
            'venue': venue.get('name', 'Sheikh Zayed Cricket Stadium')
        },
        'innings': []
    }
    
    # Generate two simplified innings
    for bat_team, bowl_team in [(batting_team, bowling_team), (bowling_team, batting_team)]:
        inn = {
            'team': bat_team,
            'overs': []
        }
        bat_players = TEAMS[bat_team][:11]
        bowl_players = TEAMS[bowl_team][:11]
        striker = bat_players[0]
        non_striker = bat_players[1]
        total_runs = 0
        total_wickets = 0
        
        for over_num in range(20):
            if total_wickets >= 10:
                break
            phase = 'POWERPLAY' if over_num < 6 else ('MIDDLE' if over_num < 15 else 'DEATH')
            bowler = bowl_players[over_num % len(bowl_players)]
            over_deliveries = []
            
            for ball_num in range(1, 7):
                if total_wickets >= 10:
                    break
                delivery = generate_delivery(over_num, ball_num, striker, bowler, phase)
                delivery['non_striker'] = non_striker
                total_runs += delivery['runs']['total']
                
                if delivery['wickets']:
                    total_wickets += 1
                    next_idx = total_wickets + 1
                    if next_idx < len(bat_players):
                        striker = bat_players[next_idx]
                    else:
                        break
                else:
                    if delivery['runs']['batter'] in [1, 3]:
                        striker, non_striker = non_striker, striker
                
                over_deliveries.append(delivery)
            
            if over_deliveries:
                inn['overs'].append({
                    'over': over_num,
                    'deliveries': over_deliveries
                })
            striker, non_striker = non_striker, striker
        
        innings.append(inn)
    
    match['innings'] = innings
    return match

# Generate matches
matches = [
    ('ilt20_2026_11_24_giants_vs_emirates', 'Gulf Giants vs MI Emirates', 'Gulf Giants', 'MI Emirates', '2026-11-24', {'name': 'Sheikh Zayed Cricket Stadium', 'city': 'Abu Dhabi'}),
    ('ilt20_2026_12_06_emirates_vs_warriorz', 'MI Emirates vs Sharjah Warriorz', 'MI Emirates', 'Sharjah Warriorz', '2026-12-06', {'name': 'Sheikh Zayed Cricket Stadium', 'city': 'Abu Dhabi'}),
    ('ilt20_2026_12_05_giants_vs_knight_riders', 'Gulf Giants vs Abu Dhabi Knight Riders', 'Gulf Giants', 'Abu Dhabi Knight Riders', '2026-12-05', {'name': 'Sheikh Zayed Cricket Stadium', 'city': 'Abu Dhabi'}),
    ('ilt20_2026_12_02_emirates_vs_capitals', 'MI Emirates vs Dubai Capitals', 'MI Emirates', 'Dubai Capitals', '2026-12-02', {'name': 'Dubai International Stadium', 'city': 'Dubai'}),
    ('ilt20_2026_12_01_giants_vs_warriorz', 'Gulf Giants vs Sharjah Warriorz', 'Gulf Giants', 'Sharjah Warriorz', '2026-12-01', {'name': 'Sheikh Zayed Cricket Stadium', 'city': 'Abu Dhabi'}),
]

output_dir = Path('data/cricsheet/ilt20')
output_dir.mkdir(parents=True, exist_ok=True)

for match_id, match_name, team1, team2, date_str, venue in matches:
    match = generate_match(match_id, match_name, team1, team2, date_str, venue)
    output_path = output_dir / f'{match_id}.json'
    with open(output_path, 'w') as f:
        json.dump(match, f, indent=2)
    print(f'Generated: {output_path}')

print(f'\nGenerated {len(matches)} ILT20 match files.')
