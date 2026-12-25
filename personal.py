"""Browser-only personal shelf. Only explicit actions travel back to Python."""

from datetime import datetime
from pathlib import Path

import streamlit as st

from location_control import read_position


_FIELDS = ("all", "title", "author")
_shelf = st.components.v2.component(
    "booktoss_personal",
    html='<div id="shelf"></div><p id="notice" role="status"></p>',
    css=Path(__file__).with_suffix(".css").read_text(encoding="utf-8"),
    js=Path(__file__).with_name("shelf_state.js").read_text(encoding="utf-8") + "\n" +
       Path(__file__).with_suffix(".js").read_text(encoding="utf-8"),
)


def _valid_title(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 160


def validate_action(action, origins, label):
    """Treat local storage and component payloads as untrusted input."""
    if not isinstance(action, dict):
        return None
    kind = action.get("kind")
    if kind == "shelf":
        return {"kind": "shelf"}
    if kind in ("origin", "restore"):
        # Drop a delayed auto-restore if the user already selected a place.
        if kind == "restore" and (not label or action.get("from") != label):
            return None
        target = action.get("label")
        if isinstance(target, str) and target in origins:
            return {"kind": "origin", "label": target}
    elif kind == "gps":
        raw = action.get("position")
        position = read_position(raw)
        if position:
            checked = raw.get("checked_at")
            if isinstance(checked, str):
                try:
                    datetime.strptime("2000/" + checked, "%Y/%m/%d %H:%M:%S")
                    position["checked_at"] = checked
                except ValueError:
                    pass
            # No arbitrary browser-provided strings in Markdown location labels.
            position["saved_name"] = "저장한 위치"
            return {"kind": "gps", "position": position}
    elif kind == "search":
        query, field = action.get("query"), action.get("field")
        if _valid_title(query) and field in _FIELDS:
            return {"kind": "search", "query": query.strip(), "field": field}
    elif kind == "multi":
        items = action.get("queries")
        if isinstance(items, list) and 2 <= len(items) <= 3 and all(map(_valid_title, items)):
            queries = list(dict.fromkeys(item.strip() for item in items))
            if len(queries) == len(items):
                return {"kind": "multi", "queries": queries}
    return None


def render_personal(origins, label, current_location, query, field):
    state = st.session_state
    restore = "_shelf_started" not in state and bool(label and not current_location and not query)
    state["_shelf_started"] = True
    data = dict(view="side", label=label, position=current_location, restore=restore, query=query or "", field=field)
    result = _shelf(key="personal_shelf", data=data, on_action_change=lambda: None)
    return validate_action(result.action, origins, label)


def render_bookcase():
    data = dict(view="home", full=st.session_state.get("full_shelf", False))
    result = _shelf(key="bookcase", data=data, on_action_change=lambda: None)
    return validate_action(result.action, {}, None)
