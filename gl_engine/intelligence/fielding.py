"""Small validated interface for dismissal and fielding attribution."""
from dataclasses import dataclass


@dataclass(frozen=True)
class FieldingRequest:
    dismissal: str
    batter: str
    bowler: str
    fielding_team: tuple
    wicketkeeper: str | None
    phase: str
    fielding_xi: tuple[str, ...] | None = None


def attribute_fielding(request, chooser):
    """Return evidence-bounded fielder IDs for a dismissal.

    The chooser may return one fielder, a run-out mapping, or None when evidence
    is unavailable. IDs must belong to the fielding XI; stumpings require the
    designated wicketkeeper. No unknown player is silently credited.
    """
    if request.dismissal not in ("caught", "caught and bowled", "stumped", "run out"):
        return None
    if request.dismissal == "caught and bowled":
        return request.bowler
    if request.dismissal == "stumped" and not request.wicketkeeper:
        raise ValueError("Stumping requires an eligible wicketkeeper")
    result = chooser(request)
    if result is None:
        return None
    if request.dismissal == "stumped" and result != request.wicketkeeper:
        raise ValueError("Stumping must credit the designated wicketkeeper")
    if request.dismissal == "run out":
        if not isinstance(result, dict) or not result:
            raise ValueError("Run-out attribution requires fielders and directness")
        if any(player not in (request.fielding_xi or request.fielding_team) for player in result):
            raise ValueError("Fielder is not in the fielding XI")
        if any(value not in ("direct", "indirect") for value in result.values()):
            raise ValueError("Invalid run-out directness")
        return result
    if result not in (request.fielding_xi or request.fielding_team):
        raise ValueError("Fielder is not in the fielding XI")
    return result
