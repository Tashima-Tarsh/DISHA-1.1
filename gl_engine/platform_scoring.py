"""Explicit platform-scoped scoring configuration and fail-closed dispatch."""
from __future__ import annotations

import hashlib
import json

from .official_scoring import RULE_VERSION, SOURCE_URL, score_official


def profile(platform: str, *, source: str | None = None, version: str | None = None) -> dict:
    """Return only a reviewed platform profile; never infer platform equivalence."""
    if platform == "Dream11":
        return {"platform": platform, "rule_version": RULE_VERSION,
                "source": SOURCE_URL, "status": "REVIEWED_CURRENT_PROFILE",
                "captain_multiplier": 2.0, "vice_captain_multiplier": 1.5}
    if platform == "HERO11":
        if not source or not version:
            raise ValueError("HERO11 requires an independently sourced scoring profile and version")
        return {"platform": platform, "rule_version": version, "source": source,
                "status": "CALLER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED",
                "captain_multiplier": None, "vice_captain_multiplier": None}
    raise ValueError("Unsupported fantasy platform")


def score_with_profile(platform: str, *, source: str | None = None, version: str | None = None, **stats) -> dict:
    """Use the real platform-specific implementation, never a renamed substitute."""
    config = profile(platform, source=source, version=version)
    if platform != "Dream11":
        raise NotImplementedError("HERO11 scoring requires its separately reviewed rule implementation")
    result = score_official(**stats)
    return {**result, "platform": platform, "platform_rule_version": config["rule_version"],
            "platform_scoring_source": config["source"],
            "scoring_equivalence_not_assumed": True}
