from gl_engine.intelligence.venue_intelligence import VenueIntelligence
import json

vi = VenueIntelligence()
stats = vi.get_venue_stats('Sheikh Zayed Cricket Stadium')
print(json.dumps(stats, indent=2))
