"""BookToss public catalog search."""

from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from threading import Lock
from time import monotonic
from urllib.parse import quote

import streamlit as st

from gangnam import CatalogError, SOURCE_URL, search_books

KST = timezone(timedelta(hours=9))


@st.cache_resource
def catalog_gate():
    return Lock(), {"next_request": 0.0}


@st.cache_data(ttl=60, max_entries=128, show_spinner=False)
def lookup(title):
    lock, state = catalog_gate()
    if not lock.acquire(blocking=False):
        raise CatalogError("다른 검색이 진행 중입니다. 잠시 뒤 다시 검색해 주세요.")
    try:
        if monotonic() < state["next_request"]:
            raise CatalogError("잠시 뒤 다시 검색해 주세요.")
        try:
            books = search_books(title)
            return books, datetime.now(KST)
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
    library = escape(book["library"] or "소장관 확인 불가")
    call_number = escape(book["call_number"] or "")
    status = book["status"]
    availability = loan_class(status)
    cover = ""
    if book["cover_url"]:
        cover = f'<span class="bt-cover-image" style="background-image:url(&quot;{escape(book["cover_url"])}&quot;)"></span>'
    author_line = f'<p class="bt-author">{author}</p>' if author else ""
    call_number_line = f'<span>청구기호 {call_number}</span>' if call_number else ""
    links = []
    if book["detail_url"]:
        links.append(f'<a href="{escape(book["detail_url"])}" target="_blank" rel="noopener">도서 상세</a>')
    if book["library"]:
        location = quote(f'서울 강남구 {book["library"]}', safe="")
        links.append(f'<a href="https://map.kakao.com/link/search/{location}" target="_blank" rel="noopener">카카오맵에서 위치 보기</a>')
    actions = f'<div class="bt-actions">{"".join(links)}</div>' if links else ""
    return f"""
    <article class="bt-card">
        <div class="bt-cover" aria-hidden="true"><span>표지 없음</span>{cover}</div>
        <div class="bt-card-body">
            <h3>{title}</h3>
            {author_line}
            <div class="bt-location"><strong>{library}</strong>{call_number_line}</div>
            {actions}
        </div>
        <span class="bt-status bt-{availability}">{escape(status)}</span>
    </article>"""


st.set_page_config(page_title="BookToss", page_icon="📚", layout="wide")
st.html(Path(__file__).with_name("catalog.css"))
st.html("""
<header class="bt-hero">
    <div class="bt-brand">BookToss</div>
    <h1>도서관 책 찾기</h1>
    <p>강남구 통합도서관 소장 도서와 대출 상태를 확인하세요.</p>
</header>
""")

with st.form("catalog-search"):
    title = st.text_input("책 제목", placeholder="예: 어린 왕자", max_chars=120)
    submitted = st.form_submit_button("검색", type="primary")

with st.expander("검색은 어떻게 진행되나요?"):
    st.markdown(
        "1. 입력한 제목으로 강남구 통합도서관에 검색합니다. 띄어쓰기나 부제가 다른 책도 나올 수 있습니다.\n"
        "2. 도서관이 반환한 첫 10건에서 소장관과 대출 상태를 읽습니다.\n"
        "3. 먼저 대출 가능한 책을 보여드립니다. 다른 상태의 책은 결과에서 함께 볼 수 있습니다."
    )

if submitted:
    st.session_state.pop("catalog_result", None)
    title = title.strip()
    if not title:
        st.warning("책 제목을 입력해 주세요.")
        st.stop()
    try:
        with st.spinner("강남구 통합도서관에 제목을 검색하고 첫 페이지의 소장관과 대출 상태를 확인하고 있어요…"):
            books, checked_at = lookup(title)
    except CatalogError as error:
        st.error(str(error))
        st.stop()

    st.session_state["catalog_result"] = title, books, checked_at

if "catalog_result" in st.session_state:
    query, books, checked_at = st.session_state["catalog_result"]
    st.subheader(f"‘{query}’ 검색 결과")
    if not books:
        st.info("검색 결과가 없습니다.")
    else:
        available = [book for book in books if loan_class(book["status"]) == "available"]
        shown = available
        if len(available) < len(books) and st.checkbox("대출 불가·상태 미확인도 보기"):
            shown = books
        st.caption(f"첫 페이지 {len(books)}건 중 {len(shown)}건 표시")
        if shown:
            st.html('<section class="bt-results" aria-label="도서 목록">' + "".join(
                book_card(book) for book in shown
            ) + "</section>")
        else:
            st.info("첫 페이지에서 대출 가능한 책을 찾지 못했습니다.")

    st.caption(f"확인 시각 {checked_at:%Y-%m-%d %H:%M:%S} (한국시간) · 대출 상태는 바뀔 수 있습니다.")
    st.link_button("강남구 통합도서관에서 확인", SOURCE_URL)
