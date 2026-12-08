"""Register ILT20 fixture: MI Emirates vs Gulf Giants."""
import sys
sys.path.insert(0, '.')

from gl_engine.universal_engine import UniversalMatchEngine

engine = UniversalMatchEngine()

# Check if already registered
existing = engine.list_available_matches()
for m in existing:
    if 'ilt20' in m.get('id', '').lower() or 'mi_emirates' in m.get('id', '').lower():
        print(f"Fixture already registered: {m['id']} - {m['name']}")
        sys.exit(0)

# MI Emirates squad (11 players for XI)
mi_players = [
    {"name": "Muhammad Waseem", "role": "BAT", "credits": 9.0, "order": 1, "bat_hand": "RHB", "bowl_style": "Right-arm medium", "projected_ownership": 85.0},
    {"name": "Kusal Perera", "role": "WK", "credits": 8.5, "order": 2, "bat_hand": "LHB", "bowl_style": "", "projected_ownership": 70.0, "is_wk": True},
    {"name": "Nicholas Pooran", "role": "WK", "credits": 9.5, "order": 3, "bat_hand": "LHB", "bowl_style": "", "projected_ownership": 75.0, "is_wk": True},
    {"name": "Kieron Pollard", "role": "AR", "credits": 9.5, "order": 4, "bat_hand": "RHB", "bowl_style": "Right-arm medium", "projected_ownership": 80.0},
    {"name": "Sherfane Rutherford", "role": "AR", "credits": 8.5, "order": 5, "bat_hand": "LHB", "bowl_style": "Right-arm fast", "projected_ownership": 45.0},
    {"name": "Romario Shepherd", "role": "AR", "credits": 8.5, "order": 6, "bat_hand": "RHB", "bowl_style": "Right-arm fast", "projected_ownership": 40.0},
    {"name": "Rashid Khan", "role": "BOWL", "credits": 9.0, "order": 7, "bat_hand": "RHB", "bowl_style": "Right-arm leg spin", "projected_ownership": 90.0},
    {"name": "Zahoor Khan", "role": "BOWL", "credits": 8.0, "order": 8, "bat_hand": "RHB", "bowl_style": "Right-arm fast", "projected_ownership": 55.0},
    {"name": "Chris Jordan", "role": "BOWL", "credits": 8.5, "order": 9, "bat_hand": "RHB", "bowl_style": "Right-arm fast", "projected_ownership": 35.0},
    {"name": "Fazalhaq Farooqi", "role": "BOWL", "credits": 8.0, "order": 10, "bat_hand": "RHB", "bowl_style": "Left-arm fast", "projected_ownership": 50.0},
    {"name": "Aayan Afzal Khan", "role": "BOWL", "credits": 7.5, "order": 11, "bat_hand": "RHB", "bowl_style": "Right-arm off spin", "projected_ownership": 25.0},
]

# Gulf Giants squad (11 players for XI)
gg_players = [
    {"name": "Ibrahim Zadran", "role": "BAT", "credits": 8.5, "order": 1, "bat_hand": "RHB", "bowl_style": "", "projected_ownership": 75.0},
    {"name": "Rahmanullah Gurbaz", "role": "WK", "credits": 9.0, "order": 2, "bat_hand": "RHB", "bowl_style": "", "projected_ownership": 80.0, "is_wk": True},
    {"name": "Heinrich Klaasen", "role": "WK", "credits": 9.0, "order": 3, "bat_hand": "RHB", "bowl_style": "", "projected_ownership": 70.0, "is_wk": True},
    {"name": "Sagar Kalyan", "role": "AR", "credits": 7.5, "order": 4, "bat_hand": "RHB", "bowl_style": "Right-arm off spin", "projected_ownership": 30.0},
    {"name": "David Wiese", "role": "AR", "credits": 8.5, "order": 5, "bat_hand": "RHB", "bowl_style": "Right-arm fast medium", "projected_ownership": 45.0},
    {"name": "Alzarri Joseph", "role": "BOWL", "credits": 8.5, "order": 6, "bat_hand": "RHB", "bowl_style": "Right-arm fast", "projected_ownership": 60.0},
    {"name": "Shamar Joseph", "role": "BOWL", "credits": 8.0, "order": 7, "bat_hand": "LHB", "bowl_style": "Right-arm fast", "projected_ownership": 40.0},
    {"name": "Tabraiz Shamsi", "role": "BOWL", "credits": 9.0, "order": 8, "bat_hand": "RHB", "bowl_style": "Left-arm wrist spin", "projected_ownership": 85.0},
    {"name": "Akeal Hosein", "role": "BOWL", "credits": 8.0, "order": 9, "bat_hand": "LHB", "bowl_style": "Left-arm spin", "projected_ownership": 50.0},
    {"name": "Chris Lynn", "role": "BAT", "credits": 8.5, "order": 10, "bat_hand": "LHB", "bowl_style": "", "projected_ownership": 65.0},
    {"name": "Dan Lawrence", "role": "BAT", "credits": 7.5, "order": 11, "bat_hand": "RHB", "bowl_style": "Right-arm off spin", "projected_ownership": 20.0},
]

payload = {
    "match_id": "custom_ilt20_mi_emirates_vs_gulf_giants_2026",
    "name": "MI Emirates vs Gulf Giants - ILT20 2026",
    "format": "T20",
    "teams": {
        "home": {"name": "MI Emirates", "code": "MIE"},
        "away": {"name": "Gulf Giants", "code": "GUG"}
    },
    "venue": {
        "name": "Sheikh Zayed Cricket Stadium",
        "city": "Abu Dhabi",
        "soil_type": "Red soil",
        "avg_first_innings": 165.0,
        "avg_second_innings": 155.0,
        "chasing_win_pct": 54.0,
        "pace_wicket_pct": 55.0,
        "spin_wicket_pct": 45.0,
        "dew_factor": 0.35,
        "pitch_nature": "Balanced with pace assistance",
        "boundaries": {"square_leg": 64, "midwicket": 68, "long_on": 72, "straight": 74, "long_off": 72, "cover": 66, "point": 62}
    },
    "toss": {
        "winner": "MI Emirates",
        "choice": "bat",
        "statement": "Pre-match placeholder - toss not yet conducted"
    },
    "playing_xi_home": mi_players,
    "playing_xi_away": gg_players,
}

result = engine.ingest_match(payload)
print(f"Fixture registered: {result.get('id')}")
print(f"Name: {result.get('name')}")
print(f"Format: {result.get('format')}")
print(f"Status: {result.get('status')}")
print(f"Home team: {result.get('teams', {}).get('home', {}).get('name')}")
print(f"Away team: {result.get('teams', {}).get('away', {}).get('name')}")
print(f"Venue: {result.get('venue', {}).get('name')}")
print(f"Home XI count: {len(result.get('playing_xi_home', []))}")
print(f"Away XI count: {len(result.get('playing_xi_away', []))}")
print(f"Data provenance: {result.get('data_provenance')}")
