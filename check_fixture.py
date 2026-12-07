from gl_engine.universal_engine import UniversalMatchEngine

engine = UniversalMatchEngine()
matches = engine.list_available_matches()
for m in matches:
    print(f'ID: {m["id"]}')
    print(f'Name: {m["name"]}')
    print(f'Format: {m["format"]}')
    print(f'Status: {m["status"]}')
    print(f'Teams: {m["teams"]}')
    print()
