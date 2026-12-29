"""Validate top bar actions before search dispatch."""
from booktoss.ui.personal import validate_action
from booktoss.search.search_jobs import SEARCH_RADII


def validate_bar(action):
    if not isinstance(action, dict):
        return {}
    kind = action.get("kind")
    if kind in ("home", "place"):
        return {"kind": kind}
    if kind not in ("multi", "search"):
        return {}
    result = validate_action(action, {}, None)
    if not result:
        return {}
    if kind == "multi":
        radius = action.get("radius")
        if type(radius) is not int or radius not in SEARCH_RADII:
            return {}
        result["radius"] = radius
    return result
