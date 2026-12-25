"""Persistent search controls, with drafts kept in the browser."""
from pathlib import Path

import streamlit as st

from personal import validate_action
from search_jobs import SEARCH_RADII

_bar = st.components.v2.component(
    "catalog_top",
    html="""
    <header>
      <div class="row">
        <button type="button" id="open-menu" aria-label="위치와 내 서재 메뉴 열기">
          <svg width="23" height="23" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
            <path d="M3 5h18M3 12h18M3 19h18"/>
          </svg>
        </button>
        <button type="button" id="home" aria-label="BookToss 홈">
          <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
            <path d="M3 6Q11 5 15 10V29Q10 25 3 25Z" fill="#287154"/>
            <path d="M17 10Q22 5 29 6V25Q22 25 17 29Z" fill="#154d39"/>
            <circle cx="16" cy="5" r="4" fill="#e69638"/>
          </svg>BookToss
        </button>
        <form id="single" role="search">
          <select aria-label="검색 조건">
            <option value="all">전체</option><option value="title">제목</option><option value="author">저자</option>
          </select>
          <input type="search" maxlength="160" placeholder="책 제목이나 작가를 검색하세요" aria-label="책 검색" required>
          <button type="submit" aria-label="검색">
            <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>
            </svg>
          </button>
        </form>
        <button id="many" aria-controls="multi" aria-expanded="false" type="button">여러 권</button>
        <button id="place" type="button" aria-haspopup="dialog">
          <svg width="19" height="21" viewBox="0 0 20 22" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path d="M18 9Q18 14 10 21Q2 14 2 9a8 8 0 1 1 16 0"/><circle cx="10" cy="9" r="2.5"/>
          </svg><span></span> ▾
        </button>
      </div>
      <form id="multi" hidden>
        <label for="titles">함께 빌릴 책 2~3권을 한 줄에 하나씩 입력하세요.</label>
        <textarea id="titles" rows="3" maxlength="482" required placeholder="채식주의자&#10;소년이 온다"></textarea>
        <div class="controls">
          <label>검색 반경 <select aria-label="검색 반경"></select></label>
          <button type="submit">공통 소장관 찾기</button>
        </div>
      </form>
    </header>""",
    css=Path(__file__).with_suffix(".css").read_text(encoding="utf8"),
    js=Path(__file__).with_suffix(".js").read_text(encoding="utf8"),
)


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


def render(label):
    state = st.session_state
    data = dict(label=label, radii=SEARCH_RADII, query=state.get("active_query", ""),
                field=state.get("active_search_field", "all"),
                draft=state.get("multi_draft"), revision=state.get("bar_revision", 0))
    with st.container(key="topbar"):
        return validate_bar(_bar(key="search_bar", data=data, on_action_change=lambda: None).action)
