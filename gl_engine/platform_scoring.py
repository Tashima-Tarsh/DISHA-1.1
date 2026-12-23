"""Platform-scoped scoring with explicit caller-attested rule equivalence."""
from __future__ import annotations

from .official_scoring import RULE_VERSION, SOURCE_URL, score_official

HERO11_EQUIVALENCE_SOURCE = "USER_ATTESTED_HERO11_DREAM11_EQUIVALENCE_2026_12_23"


def profile(platform: str, *, source: str | None = None, version: str | None = None) -> dict:
    """Return the configured platform profile without claiming external verification."""
    if platform == "Dream11":
        return {"platform": platform, "rule_version": RULE_VERSION,
                "source": SOURCE_URL, "status": "REVIEWED_CURRENT_PROFILE",
                "captain_multiplier": 2.0, "vice_captain_multiplier": 1.5}
    if platform == "HERO11":
        return {"platform": platform, "rule_version": RULE_VERSION,
                "source": source or HERO11_EQUIVALENCE_SOURCE,
                "status": "CALLER_ATTESTED_DREAM11_EQUIVALENT_NOT_INDEPENDENTLY_VERIFIED",
                "captain_multiplier": 2.0, "vice_captain_multiplier": 1.5}
    raise ValueError("Unsupported fantasy platform")


def score_with_profile(platform: str, *, source: str | None = None, version: str | None = None, **stats) -> dict:
    """Use the shared cricket calculation only for the explicit HERO11 product decision."""
    config = profile(platform, source=source, version=version)
    result = score_official(**stats)
    return {**result, "platform": platform, "platform_rule_version": config["rule_version"],
            "platform_scoring_source": config["source"],
            "platform_scoring_status": config["status"],
            "scoring_equivalence_not_assumed": platform == "Dream11",
            "scoring_equivalence_status": ("NOT_APPLICABLE" if platform == "Dream11" else
                                           "CALLER_ATTESTED_NOT_INDEPENDENTLY_VERIFIED")}
