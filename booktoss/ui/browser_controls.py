"""Register the exact browser assets used by this deployment.

Streamlit Cloud can update the entrypoint while older imports and component
definitions remain alive. Re-read the tiny assets and version their names.
"""
from hashlib import sha256

import streamlit as st

from booktoss.paths import UI_ASSETS_DIR
from booktoss.ui.personal import validate_action
from booktoss.ui.search_bar import validate_bar
from booktoss.search.search_jobs import SEARCH_RADII


@st.cache_resource
def _register(name, html, css, js):
    version = sha256("\0".join((html, css, js)).encode()).hexdigest()[:16]
    return st.components.v2.component(f"booktoss_{name}_{version}", html=html, css=css, js=js)


def _control(name):
    def asset(filename):
        return (UI_ASSETS_DIR / filename).read_text(encoding="utf8")

    js = asset(name + ".js")
    if name == "personal":
        html = '<div id="shelf"></div><p id="notice" role="status"></p>'
        js = asset("shelf_state.js") + "\n" + js
    elif name == "location_control":
        html = '<button type="button">현재 위치 사용</button>'
    else:
        html = asset(name + ".html")
    return _register(name, html, asset(name + ".css"), js)


def location_button(**kwargs):
    return _control("location_control")(**kwargs)


def render_personal(origins, label, current_location, query, field):
    state = st.session_state
    restore = "_shelf_started" not in state and bool(label and not current_location and not query)
    state["_shelf_started"] = True
    data = dict(view="side", label=label, position=current_location, restore=restore, query=query or "", field=field)
    result = _control("personal")(key="personal_shelf", data=data, on_action_change=lambda: None)
    return validate_action(result.action, origins, label)


def render_bookcase():
    data = dict(view="home", full=st.session_state.get("full_shelf", False))
    result = _control("personal")(key="bookcase", data=data, on_action_change=lambda: None)
    return validate_action(result.action, {}, None)


def render_search(label):
    state = st.session_state
    data = dict(label=label, radii=SEARCH_RADII, query=state.get("active_query", ""),
                field=state.get("active_search_field", "all"),
                draft=state.get("multi_draft"), revision=state.get("bar_revision", 0))
    with st.container(key="topbar"):
        return validate_bar(_control("search_bar")(key="search_bar", data=data, on_action_change=lambda: None).action)
