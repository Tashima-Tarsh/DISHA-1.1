from gl_engine.intelligence.venue_intelligence import VenueIntelligence

vi = VenueIntelligence()
print(f'Total matches loaded: {len(vi.matches)}')
for m in vi.matches:
    print(f'  Venue: {m["info"].get("venue")}')
stats = vi.get_venue_stats('Sheikh Zayed Cricket Stadium')
print(f'Status: {stats["status"]}')
print(f'Matches analyzed: {stats["matches_analyzed"]}')
if stats['status'] == 'AVAILABLE':
    print(f'First innings avg: {stats["first_innings"]["average"]}')
    print(f'Second innings avg: {stats["second_innings"]["average"]}')
