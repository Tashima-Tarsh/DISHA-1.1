"""Platform-scoped scoring; HERO11 is the configured Dream11 instance."""
from __future__ import annotations

from .official_scoring import RULE_VERSION, SOURCE_URL, score_official

HERO11_PROFILE_STATUS = "USER_CONFIGURED_DREAM11_INSTANCE"
HERO11_PROFILE_SOURCE = "USER_CONFIRMED_HERO11_IS_DREAM11_INSTANCE_2026_12_24"


def profile(platform: str, *, source: str | None = None, version: str | None = None) -> dict:
    """Return the fixed platform profile; supplied source/version never changes rules."""
    if platform not in ("Dream11", "HERO11"):
        raise ValueError("Unsupported fantasy platform")
    if version is not None and version != RULE_VERSION:
        raise ValueError("Requested platform scoring version is not supported")
    return {"platform": platform, "rule_version": RULE_VERSION,
            "source": source or SOURCE_URL,
            "instance_attestation": None if platform == "Dream11" else HERO11_PROFILE_SOURCE,
            "status": "REVIEWED_CURRENT_PROFILE" if platform == "Dream11" else HERO11_PROFILE_STATUS,
            "captain_multiplier": 2.0, "vice_captain_multiplier": 1.5,
            "scoring_engine": "DREAM11_SHARED_OFFICIAL_PROFILE",
            "platform_profile_scope": "USER_CONFIGURED_HERO11_INSTANCE" if platform == "HERO11" else "DREAM11"}


def score_with_profile(platform: str, *, source: str | None = None, version: str | None = None, **stats) -> dict:
    """Both configured platforms use the same Dream11 scoring implementation."""
    config = profile(platform, source=source, version=version)
    result = score_official(**stats)
    return {**result, "platform": platform, "platform_rule_version": config["rule_version"],
            "platform_scoring_source": config["source"],
            "platform_scoring_status": config["status"],
            "scoring_equivalence_not_assumed": platform == "Dream11",
            "scoring_equivalence_status": ("NOT_APPLICABLE" if platform == "Dream11" else HERO11_PROFILE_STATUS)}
