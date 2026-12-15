"""BookToss public catalog search."""

from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from threading import Lock
from time import monotonic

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


def book_card(book):
    title = escape(book["title"])
    author = escape(book["author"] or "")
    library = escape(book["library"] or "소장관 확인 불가")
    call_number = escape(book["call_number"] or "")
    status = book["status"]
    availability = "available" if status.startswith(("대출가능", "대출 가능")) else (
        "unavailable" if status.startswith(("대출불가", "대출 불가")) else "unknown"
    )
    cover = ""
    if book["cover_url"]:
        cover = f'<span class="bt-cover-image" style="background-image:url(&quot;{escape(book["cover_url"])}&quot;)"></span>'
    author_line = f'<p class="bt-author">{author}</p>' if author else ""
    call_number_line = f'<span>청구기호 {call_number}</span>' if call_number else ""
    return f"""
    <article class="bt-card">
        <div class="bt-cover" aria-hidden="true"><span>표지 없음</span>{cover}</div>
        <div class="bt-card-body">
            <h3>{title}</h3>
            {author_line}
            <div class="bt-location"><strong>{library}</strong>{call_number_line}</div>
        </div>
        <span class="bt-status bt-{availability}">{escape(status)}</span>
    </article>"""


st.set_page_config(page_title="BookToss", page_icon="📚", layout="centered")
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

if submitted:
    title = title.strip()
    if not title:
        st.warning("책 제목을 입력해 주세요.")
        st.stop()
    try:
        with st.spinner("강남구 통합도서관에서 검색 중…"):
            books, checked_at = lookup(title)
    except CatalogError as error:
        st.error(str(error))
        st.stop()

    if not books:
        st.info("검색 결과가 없습니다.")
    else:
        st.subheader("검색 결과")
        st.caption(f"첫 페이지 {len(books)}건")
        st.html('<section class="bt-results" aria-label="도서 목록">' + "".join(
            book_card(book) for book in books
        ) + "</section>")

    st.caption(f"확인 시각 {checked_at:%Y-%m-%d %H:%M:%S} (한국시간) · 대출 상태는 바뀔 수 있습니다.")
    st.link_button("강남구 통합도서관에서 확인", SOURCE_URL)
