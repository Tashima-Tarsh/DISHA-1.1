"""Train T20 delivery model from Cricsheet data."""
import sys
sys.path.insert(0, '.')
import json
from gl_engine.intelligence.delivery import train, save_json, DeliveryModel, VERSION, STATUS

# Train the model from the Cricsheet matches directory
artifact = train(
    source='data/cricsheet/matches',
    gender='male',
    min_rows=50
)

print(f"Model trained successfully!")
print(f"Version: {artifact['version']}")
print(f"Status: {artifact['status']}")
print(f"Gender: {artifact['gender']}")
print(f"As of: {artifact['as_of']}")
print(f"Train end: {artifact['train_end']}")
print(f"Calibration end: {artifact['calibration_end']}")
print(f"Archive SHA256: {artifact['archive_sha256']}")
print(f"Counts: {artifact['counts']}")
print(f"Match counts: {artifact['match_counts']}")
print(f"Metrics: {json.dumps(artifact['metrics'], indent=2)}")

# Save the model artifact
import os
os.makedirs('models', exist_ok=True)
save_json('models/delivery_model_v1.json', artifact)
print(f"\nModel saved to models/delivery_model_v1.json")

# Verify loading
loaded = DeliveryModel(json.loads(open('models/delivery_model_v1.json').read()))
print(f"Model loaded successfully - {len(loaded.index)} features")
