"""Browser-only personal shelf. Only explicit actions travel back to Python."""

from datetime import datetime
from pathlib import Path

import streamlit as st

from location_control import read_position


_FIELDS = ("all", "title", "author")
_shelf = st.components.v2.component(
    "booktoss_personal",
    html="""
    <details>
      <summary>내 서재 · 즐겨찾기 및 최근 검색</summary>
      <div id="shelf"></div>
      <p id="notice" role="status"></p>
    </details>
    """,
    css="""
    details {border:1px solid #d2e1d8;border-radius:14px;background:#f8fbf9;color:#21382f;font:inherit;font-size:.94rem;}
    summary {cursor:pointer;font-weight:650;padding:.7rem 1rem;color:#285f46;}
    #shelf {padding:0 1rem .8rem;}
    h3 {font-size:1rem;margin:.8rem 0 .4rem;}
    p {color:#506057;font-size:.88rem;margin:.4rem 0;line-height:1.5;}
    #notice:not(:empty) {margin:0 1rem .75rem;font-weight:600;}
    form, .row, .items, .chip, label {display:flex;align-items:center;gap:.35rem;flex-wrap:wrap;}
    .items,.row {margin:.4rem 0;}
    .chip {background:white;border-radius:10px;border:1px solid #cedbd2;max-width:100%;gap:0;flex-wrap:nowrap;}
    input,button {font:inherit;min-height:2.2rem;color:inherit;}
    input[type=text] {border:1px solid #9ab0a4;background:white;padding:0 .65rem;border-radius:9px;flex:1;min-width:7rem;}
    input[type=checkbox] {margin:0 .1rem 0 .6rem;accent-color:#285f46;width:1rem;cursor:pointer;}
    button {border:1px solid #b3cbbd;cursor:pointer;background:#fff;border-radius:9px;padding:.3rem .65rem;overflow-wrap:anywhere;}
    .chip button {border:0;text-align:left;}
    button.primary {background:#285f46;color:#fff;border-color:#285f46;}
    button:hover:not(:disabled) {box-shadow:inset 0 0 0 2px #709681;}
    button:disabled {opacity:.55;cursor:default;}
    button:focus-visible, summary:focus-visible,input:focus-visible {outline:2px solid #285f46;outline-offset:2px;}
    """,
    js=Path(__file__).with_name("personal.js").read_text(encoding="utf-8"),
)


def _valid_title(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 160


def validate_action(action, origins, label):
    """Treat local storage and component payloads as untrusted input."""
    if not isinstance(action, dict):
        return None
    kind = action.get("kind")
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
    data = dict(label=label, position=current_location, restore=restore, query=query or "", field=field)
    result = _shelf(key="personal_shelf", data=data, on_action_change=lambda: None)
    return validate_action(result.action, origins, label)
