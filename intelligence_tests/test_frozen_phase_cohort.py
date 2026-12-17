import numpy as np

from scripts.evaluate_frozen_phase_cohort import vectorize


def test_categorical_and_numeric_frozen_features():
    vector = vectorize(type("Model", (), {"artifact": {"features": ["batter=a", "phase=POWERPLAY"]}})(),
                       ["batter=a", "phase=POWERPLAY"], {"batter": "a", "phase": "POWERPLAY"})
    assert vector.tolist() == [1.0, 1.0]
