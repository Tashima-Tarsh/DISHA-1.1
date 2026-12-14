"""Competition-calibrated phase scoring and opportunity for joint simulation."""
from collections import defaultdict


def phase_rates(documents, *, gender="male", match_format="T20", before=None):
    totals = defaultdict(lambda: {"deliveries": 0, "runs": 0, "wickets": 0})
    for _, doc in documents:
        info = doc["info"]
        if info.get("gender") != gender or info.get("match_type") != match_format:
            continue
        if before and max(info["dates"]) >= before.isoformat():
            continue
        for innings in doc.get("innings", []):
            for over in innings.get("overs", []):
                phase = "POWERPLAY" if over["over"] < 6 else "MIDDLE" if over["over"] < 15 else "DEATH"
                stats = totals[phase]
                for row in over["deliveries"]:
                    stats["deliveries"] += 1
                    stats["runs"] += row["runs"]["total"]
                    stats["wickets"] += len(row.get("wickets", []))
    return {phase: {"runs_per_delivery": values["runs"] / values["deliveries"] if values["deliveries"] else 1.0,
                    "wicket_rate": values["wickets"] / values["deliveries"] if values["deliveries"] else 0.0,
                    "deliveries": values["deliveries"]} for phase, values in totals.items()}


def shrink_phase_rates(observed, global_rates, strength=200):
    result = {}
    for phase, global_rate in global_rates.items():
        stats = observed.get(phase, {"deliveries": 0, "runs": 0, "wickets": 0})
        stats = {"deliveries": stats.get("deliveries", 0), "runs": stats.get("runs", 0), "wickets": stats.get("wickets", 0)}
        result[phase] = {
            "runs_per_delivery": (stats["runs"] + global_rate["runs_per_delivery"] * strength) / (stats["deliveries"] + strength),
            "wicket_rate": (stats["wickets"] + global_rate["wicket_rate"] * strength) / (stats["deliveries"] + strength),
            "deliveries": stats["deliveries"]}
    return result
