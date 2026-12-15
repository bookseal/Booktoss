"""BookToss public catalog search."""

from datetime import datetime, timedelta, timezone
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


st.set_page_config(page_title="BookToss", page_icon="📚", layout="centered")
st.title("📚 BookToss")
st.caption("강남구 통합도서관 소장 도서 검색")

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

    st.caption(f"확인 시각 {checked_at:%Y-%m-%d %H:%M:%S} (한국시간) · 대출 상태는 바뀔 수 있습니다.")
    st.link_button("강남구 통합도서관에서 확인", SOURCE_URL)
    if not books:
        st.info("검색 결과가 없습니다.")
    else:
        st.caption(f"도서관이 반환한 첫 페이지 {len(books)}건")
        for book in books:
            with st.container(border=True):
                st.text(book["title"])
                if book["author"]:
                    st.text(book["author"])
                st.text(book["library"] or "소장관 확인 불가")
                if book["call_number"]:
                    st.text(f'청구기호 {book["call_number"]}')
                st.text(book["status"])
