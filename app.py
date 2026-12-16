"""BookToss public catalog search."""

from datetime import datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
from urllib.parse import quote

import streamlit as st

from gangnam import CatalogError, PAGE_SIZE, SOURCE_URL, search_books

KST = timezone(timedelta(hours=9))
LIBRARIES = json.loads(Path(__file__).with_name("library_locations.json").read_text(encoding="utf-8"))
LIBRARY_ALIASES = {"논현문화마루(별관)": "논현문화마루도서관(별관)"}


@st.cache_resource
def catalog_gate():
    return Lock(), {"next_request": 0.0}


@st.cache_data(ttl=60, max_entries=128, show_spinner=False)
def lookup(query, page):
    lock, state = catalog_gate()
    if not lock.acquire(blocking=False):
        raise CatalogError("다른 검색이 진행 중입니다. 잠시 뒤 다시 검색해 주세요.")
    try:
        delay = state["next_request"] - monotonic()
        if delay > 0:
            sleep(delay)
        try:
            books, total = search_books(query, page)
            return books, total, datetime.now(KST)
        finally:
            state["next_request"] = monotonic() + 3
    finally:
        lock.release()


def loan_class(status):
    if status.startswith(("대출가능", "대출 가능")):
        return "available"
    if status.startswith(("대출불가", "대출 불가")):
        return "unavailable"
    return "unknown"


def book_card(book):
    title = escape(book["title"])
    author = escape(book["author"] or "")
    library_name = "".join((book["library"] or "").split())
    canonical_name = LIBRARY_ALIASES.get(library_name, library_name)
    library = escape(canonical_name or "소장관 확인 불가")
    branch = LIBRARIES.get(canonical_name)
    room = escape(book["room"] or "")
    call_number = escape(book["call_number"] or "")
    status = book["status"]
    availability = loan_class(status)
    cover = ""
    if book["cover_url"]:
        cover = f'<img class="bt-cover-image" src="{escape(book["cover_url"])}" alt="" loading="lazy" decoding="async">'
    author_line = f'<p class="bt-author">{author}</p>' if author else ""
    call_number_line = f'<span>청구기호 {call_number}</span>' if call_number else ""
    links = []
    if book["detail_url"]:
        links.append(f'<a href="{escape(book["detail_url"])}" target="_blank" rel="noopener">도서 상세</a>')
    if book["library"]:
        location = quote(f"서울 강남구 {canonical_name}", safe="")
        links.append(f'<a href="https://map.naver.com/p/search/{location}" target="_blank" rel="noopener">네이버 지도에서 위치 보기</a>')
    room_line = f"<span>{room}</span>" if room else ""
    branch_line = ""
    if branch:
        address = escape(branch["address"])
        phone = escape(branch["phone"])
        branch_line = f'<p class="bt-branch-info">{address} · {phone}</p>'
    actions = f'<div class="bt-actions">{"".join(links)}</div>' if links else ""
    return f"""
    <article class="bt-card">
        <div class="bt-cover" aria-hidden="true"><span>표지 없음</span>{cover}</div>
        <div class="bt-card-body">
            <h3>{title}</h3>
            {author_line}
            <div class="bt-location"><strong>{library}</strong>{room_line}{call_number_line}</div>
            {branch_line}
            {actions}
        </div>
        <span class="bt-status bt-{availability}">{escape(status)}</span>
    </article>"""


st.set_page_config(page_title="BookToss", page_icon="📚", layout="wide")
st.html(Path(__file__).with_name("catalog.css"))


def run_search(query, page):
    try:
        with st.spinner("강남구 통합도서관에서 검색하고 대출 상태를 확인하고 있어요…"):
            books, total, checked_at = lookup(query, page)
    except CatalogError as error:
        st.error(str(error))
        return
    st.session_state["catalog_result"] = query, page, books, total, checked_at


st.html("""
<header class="bt-hero">
    <h1>BookToss</h1>
    <p>강남구 통합도서관 소장 도서 검색</p>
</header>
""")
with st.form("catalog-search", border=False):
    input_column, button_column = st.columns([7, 1.4], vertical_alignment="bottom")
    with input_column:
        title = st.text_input("책 검색", placeholder="제목, 저자 또는 ISBN", max_chars=160, label_visibility="collapsed")
    with button_column:
        submitted = st.form_submit_button("검색", type="primary", use_container_width=True)

flow = st.empty()
if submitted:
    st.session_state["search_started"] = True
if not st.session_state.get("search_started"):
    flow.html(Path(__file__).with_name("search-flow.html"))
else:
    flow.empty()

if submitted:
    query = title.strip()
    if not query:
        st.warning("제목, 저자 또는 ISBN을 입력해 주세요.")
    else:
        run_search(query, 1)

if "catalog_result" not in st.session_state:
    st.caption("검색 조건을 좁히려면 ‘서명:어린 왕자 저자:생텍쥐페리’처럼 입력하세요.")

with st.container(border=True):
    st.subheader("서비스 기술과 운영")
    technology, operation = st.columns(2, gap="large")
    with technology:
        st.markdown("**기술 구성**")
        st.markdown("Python · Streamlit · `requests` · BeautifulSoup")
        st.markdown(
            "검색어를 강남구 통합도서관에 요청하고, 응답 HTML에서 책 정보와 대출 상태를 읽어 "
            "화면에 보여줍니다. 현재 검색 흐름은 LLM이나 별도 데이터베이스를 사용하지 않습니다."
        )
        st.markdown(
            "검색 결과는 앱 안에서 60초간 캐시합니다. 동시에 여러 검색이 겹치지 않도록 한 번에 "
            "하나씩 처리하고, 요청 사이에 최소 3초 간격을 둡니다."
        )
    with operation:
        st.markdown("**배포 및 운영 현황**")
        st.markdown(
            "현재 앱은 [Streamlit Community Cloud](https://booktoss.streamlit.app)에서 실행되며, "
            "배포 소스는 GitHub 저장소의 `deploy-gangnam-preview` 브랜치 `app.py`입니다. "
            "검색 기능 변경은 [GitHub PR #13](https://github.com/bookseal/Booktoss/pull/13)에서 검토 중입니다."
        )
        st.markdown(
            "이전 데모는 Oracle Cloud(k3s)에서 Nginx 리버스 프록시와 SSL 자동화를 사용해 "
            "운영했습니다. [이전 데모 주소](https://booktoss.bit-habit.com)는 현재 중단 안내를 표시합니다."
        )
        st.markdown("[GitHub 저장소](https://github.com/bookseal/Booktoss)")

if "catalog_result" in st.session_state:
    query, page, books, total, checked_at = st.session_state["catalog_result"]
    st.subheader(f"‘{query}’ 검색 결과")
    if not books:
        st.info("검색 결과가 없습니다.")
    else:
        available = [book for book in books if loan_class(book["status"]) == "available"]
        shown = available
        if len(available) < len(books) and st.checkbox("대출 불가·상태 미확인도 보기"):
            shown = books
        total_label = f"전체 {total:,}건 · " if total is not None else ""
        st.caption(f"{total_label}{page}페이지 {len(books)}건 중 {len(shown)}건 표시")
        if shown:
            st.html('<section class="bt-results" aria-label="도서 목록">' + "".join(
                book_card(book) for book in shown
            ) + "</section>")
        else:
            st.info("이 페이지에서 대출 가능한 책을 찾지 못했습니다.")
        previous, following = st.columns(2)
        if previous.button("이전 페이지", disabled=page == 1):
            run_search(query, page - 1)
            if st.session_state["catalog_result"][1] == page - 1:
                st.rerun()
        has_next = page * PAGE_SIZE < total if total is not None else len(books) == PAGE_SIZE
        if following.button("다음 페이지", disabled=not has_next):
            run_search(query, page + 1)
            if st.session_state["catalog_result"][1] == page + 1:
                st.rerun()

    st.caption(f"확인 시각 {checked_at:%Y-%m-%d %H:%M:%S} (한국시간) · 대출 상태는 바뀔 수 있습니다.")
    st.link_button("강남구 통합도서관에서 확인", SOURCE_URL)
