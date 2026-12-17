"""BookToss public catalog search."""

from datetime import datetime, timedelta, timezone
from base64 import b64encode
from html import escape
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
from urllib.parse import quote

import streamlit as st

from seoul_catalog import TARGETS, REGIONS, SOURCE_URL, CatalogUpdate, search_all
from library_directory import find_library, distance_km

KST = timezone(timedelta(hours=9))
SOURCE_COUNT = len(TARGETS)
RESULT_PAGE_SIZE = 100


@st.cache_resource
def catalog_gate():
    return Lock(), {"next_request": 0.0, "cache": OrderedDict()}


def stream_search(query):
    lock, state = catalog_gate()
    if not lock.acquire(blocking=False):
        for target in TARGETS:
            yield CatalogUpdate(target, [], 0, "다른 검색이 진행 중입니다. 잠시 뒤 다시 검색해 주세요.")
        return
    try:
        cache = state["cache"]
        now = monotonic()
        if query in cache and now - cache[query][0] < 60:
            yield from cache[query][1]
            return
        delay = state["next_request"] - now
        if delay > 0:
            sleep(delay)
        updates = []
        try:
            for update in search_all(query):
                updates.append(update)
                yield update
            cache[query] = (monotonic(), updates)
            cache.move_to_end(query)
            while len(cache) > 16:
                cache.popitem(last=False)
        finally:
            state["next_request"] = monotonic() + 3
    finally:
        lock.release()


def loan_class(status):
    if status.startswith(("대출가능", "대출 가능", "관외대출가능", "관외 대출가능", "관외 대출 가능")):
        return "available"
    if status.startswith(("대출불가", "대출 불가", "대출중", "대출 중", "관외 대출중", "관외대출중", "방문 대출불가", "책가방대출중")):
        return "unavailable"
    return "unknown"


def book_card(book, region):
    title = escape(book["title"])
    author = escape(book["author"] or "")
    library_name = book["library"] or "소장관 미제공"
    branch = book.get("branch")
    canonical_name = branch["name"] if branch else library_name
    library = escape(canonical_name)
    distance = book.get("distance_km")
    distance_line = (
        f'<span class="bt-distance">수서역에서 직선 약 {distance:.1f}km</span>'
        if distance is not None else '<span class="bt-distance">거리 정보 없음</span>'
    )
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
    if book["library"] and "," not in book["library"]:
        location = quote(f"서울 {region} {canonical_name}", safe="")
        links.append(f'<a href="https://map.naver.com/p/search/{location}" target="_blank" rel="noopener">네이버 지도에서 위치 보기</a>')
    room_line = f"<span>{room}</span>" if room else ""
    source_line = f'<span>{escape(region)}</span>'
    branch_line = ""
    if branch:
        address = escape(branch.get("address", ""))
        phone = escape(branch.get("phone", ""))
        contact = " · ".join(value for value in (address, phone) if value)
        if contact:
            branch_line = f'<p class="bt-branch-info">{contact}</p>'
    actions = f'<div class="bt-actions">{"".join(links)}</div>' if links else ""
    return f"""
    <article class="bt-card">
        <div class="bt-cover" aria-hidden="true"><span>표지 없음</span>{cover}</div>
        <div class="bt-card-body">
            <h3>{title}</h3>
            {author_line}
            <div class="bt-location"><strong>{library}</strong>{distance_line}{room_line}{call_number_line}{source_line}</div>
            {branch_line}
            {actions}
        </div>
        <span class="bt-status bt-{availability}">{escape(status)}</span>
    </article>"""


st.set_page_config(page_title="BookToss", page_icon="📚", layout="wide")
st.html(Path(__file__).with_name("catalog.css"))


def service_icon(filename):
    icon = Path(__file__).with_name("assets") / "icons" / filename
    return "data:image/svg+xml;base64," + b64encode(icon.read_bytes()).decode("ascii")


def create_statuses():
    return {
        region: {"expected": sum(target["region"] == region for target in TARGETS),
                 "completed": 0, "count": 0, "available": 0, "unknown": 0, "errors": []}
        for region in REGIONS
    }


def render_region_status(panel, statuses):
    cards = []
    for region, state in statuses.items():
        finished = state["completed"] == state["expected"]
        if not finished:
            css, icon, label = "running", "", "검색 중"
        elif len(state["errors"]) == state["expected"]:
            css, icon, label = "error", "!", "응답 미확인"
        elif state["errors"]:
            css, icon, label = "partial", "!", "일부 미확인"
        else:
            css, icon, label = "success", "✓", "완료"
        detail = f'{state["count"]:,}건 · 대출 가능 {state["available"]:,}건'
        if state["unknown"]:
            detail += f' · 상태 미확인 {state["unknown"]:,}건'
        if not finished or state["errors"]:
            detail += f' · {state["completed"]}/{state["expected"]}개 처리'
        errors = ""
        if state["errors"]:
            errors = '<details><summary>미확인 검색원</summary>' + "".join(
                f'<p>{escape(name)}: {escape(message)}</p>' for name, message in state["errors"]
            ) + '</details>'
        cards.append(f"""
            <li class="bt-search-source bt-source-{css}">
                <div class="bt-source-heading"><strong>{region}</strong>
                    <span class="bt-source-state"><span class="bt-source-icon" aria-hidden="true">{icon}</span>{label}</span>
                </div><p>{detail}</p>{errors}
            </li>
        """)
    completed = sum(state["completed"] for state in statuses.values())
    panel.html(f"""
        <section class="bt-search-progress" aria-label="지역별 검색 상태" role="status">
            <div class="bt-progress-heading"><strong>서울 25개 자치구 검색 상태</strong><span>{completed} / {SOURCE_COUNT}개 검색원 처리</span></div>
            <ul class="bt-search-sources" tabindex="0" aria-label="25개 자치구 검색 상태 목록">{"".join(cards)}</ul>
        </section>
    """)


def render_books(summary, results, books, total, available_only, searching=False, limit=RESULT_PAGE_SIZE):
    shown = [book for book in books if loan_class(book["status"]) == "available"] if available_only else books
    scope = "현재까지" if searching else "검색 종료"
    summary.caption(f"{scope} · 검색원별 최대 100건 · 검색 결과 {total:,}건 중 {len(books):,}건 수신 · {len(shown):,}건 중 {min(limit, len(shown)):,}건 표시 · 수서역에서 가까운 순")
    if shown:
        results.html('<section class="bt-results" aria-label="도서 목록">' + "".join(
            book_card(book, book["region"]) for book in shown[:limit]
        ) + "</section>")
    elif searching:
        results.info("다른 도서관의 응답을 기다리고 있습니다.")
    elif not books:
        results.info("확인된 검색 결과가 없습니다. 지역별 검색 상태를 확인해 주세요.")
    else:
        results.info("대출 가능한 도서를 찾지 못했습니다. 체크를 해제하면 다른 대출 상태의 도서도 볼 수 있습니다.")
    return len(shown)


def run_combined_search(query, progress, summary, results):
    books = []
    total = 0
    statuses = create_statuses()
    render_region_status(progress, statuses)
    render_books(summary, results, books, total, True, searching=True)
    for update in stream_search(query):
        target = update.target
        state = statuses[target["region"]]
        state["completed"] += 1
        if update.error:
            state["errors"].append((target["name"], update.error))
        else:
            total += update.total
            state["count"] += len(update.books)
            for raw in update.books:
                book = dict(raw)
                book["branch"] = find_library(book["region"], book["library"])
                book["distance_km"] = distance_km(book["branch"])
                books.append(book)
                state["available"] += loan_class(book["status"]) == "available"
                state["unknown"] += loan_class(book["status"]) == "unknown"
            books.sort(key=lambda book: (
                book["distance_km"] is None,
                book["distance_km"] if book["distance_km"] is not None else float("inf"),
                book["title"].casefold(),
            ))
        render_region_status(progress, statuses)
        render_books(summary, results, books, total, True, searching=True)
    st.session_state["seoul_catalog_result"] = query, books, total, datetime.now(KST), statuses


st.html("""
<header class="bt-hero">
    <h1>BookToss</h1>
    <p>서울 25개 자치구 도서관에서 찾고 수서역에서 가까운 순서로 보여드려요</p>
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

search_hint = st.empty()
if not st.session_state.get("search_started"):
    search_hint.caption("제목·저자·ISBN으로 검색합니다. 검색원별 최대 100건씩 가져와 수서역 기준 직선거리순으로 정렬합니다.")
else:
    search_hint.empty()

services = st.empty()
if not st.session_state.get("search_started"):
    services.html(f'''
<section class="bt-services" aria-labelledby="bt-services-title">
  <h2 id="bt-services-title">서비스 기술과 운영</h2>
  <p class="bt-services-intro">검색 화면을 구성하고 도서 정보를 가져오는 구성요소와 배포 환경</p>
  <h3>검색 앱</h3>
  <ul class="bt-service-grid bt-service-grid-tech">
    <li class="bt-service-card"><img src="{service_icon("python.svg")}" alt="" aria-hidden="true"><h4>Python</h4><p class="bt-service-type">프로그래밍 언어</p><p>검색 요청과 결과 처리 로직 작성</p></li>
    <li class="bt-service-card"><img src="{service_icon("streamlit.svg")}" alt="" aria-hidden="true"><h4>Streamlit</h4><p class="bt-service-type">웹 앱 프레임워크</p><p>Python 기반 검색 화면 구성</p></li>
    <li class="bt-service-card"><img src="{service_icon("http.svg")}" alt="" aria-hidden="true"><h4>Requests</h4><p class="bt-service-type">HTTP 클라이언트 라이브러리</p><p>서울시 통합검색에 검색 요청 전송</p></li>
    <li class="bt-service-card"><img src="{service_icon("html.svg")}" alt="" aria-hidden="true"><h4>ElementTree</h4><p class="bt-service-type">Python XML 파서</p><p>서울시 통합검색 결과에서 도서 정보 추출</p></li>
  </ul>
  <h3>배포와 운영</h3>
  <ul class="bt-service-grid bt-service-grid-ops">
    <li class="bt-service-card"><img src="{service_icon("streamlit.svg")}" alt="" aria-hidden="true"><h4><a href="https://booktoss.streamlit.app" target="_blank" rel="noopener">Streamlit Community Cloud</a></h4><p class="bt-service-type">앱 호스팅·자동 배포 플랫폼</p><p><code>main/app.py</code> 실행 및 변경사항 자동 반영</p></li>
    <li class="bt-service-card"><img src="{service_icon("github.svg")}" alt="" aria-hidden="true"><h4><a href="https://github.com/bookseal/Booktoss" target="_blank" rel="noopener">GitHub</a></h4><p class="bt-service-type">코드 저장소·리뷰 플랫폼</p><p>소스 이력·PR 리뷰·<code>main</code> 브랜치 관리</p></li>
    <li class="bt-service-card"><img src="{service_icon("cloud.svg")}" alt="" aria-hidden="true"><h4>Oracle Cloud</h4><p class="bt-service-type">이전 데모 클라우드 인프라</p><p>k3s 기반 이전 실행 환경 · 현재 데모 중단</p></li>
    <li class="bt-service-card"><img src="{service_icon("nginx.svg")}" alt="" aria-hidden="true"><h4>NGINX</h4><p class="bt-service-type">역방향 프록시</p><p>이전 데모 HTTPS 요청 전달</p></li>
    <li class="bt-service-card"><img src="{service_icon("ssl.svg")}" alt="" aria-hidden="true"><h4>SSL 자동화</h4><p class="bt-service-type">TLS 인증서 자동화</p><p>이전 데모 인증서 발급과 갱신</p></li>
  </ul>
  <p class="bt-service-note">검색 흐름: 서울시 통합검색 · 25개 자치구 및 별도 공공도서관 검색원 · 검색원별 최대 100건 · 수서역 기준 직선거리순 정렬 · 검색 결과 60초 캐시</p>
  <p class="bt-service-legacy">주소 위치를 기준으로 계산한 대략적인 직선거리입니다. 일부 지점은 주소·지도 자료상 위치가 근사치일 수 있습니다. 좌표 자료: <a href="https://lib.seoul.go.kr/slibsrch/main" target="_blank" rel="noopener">서울도서관</a> · <a href="https://www.data.go.kr/data/15013109/standard.do" target="_blank" rel="noopener">전국도서관표준데이터</a> · <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>.</p>
  <p class="bt-service-legacy">이전 데모 주소: <a href="https://booktoss.bit-habit.com" target="_blank" rel="noopener">booktoss.bit-habit.com</a> · 현재 중단 안내</p>
</section>
''')
else:
    services.empty()

new_query = title.strip() if submitted else ""
if submitted and not new_query:
    st.warning("제목, 저자 또는 ISBN을 입력해 주세요.")

saved_result = st.session_state.get("seoul_catalog_result")
if new_query or saved_result:
    query = new_query or saved_result[0]
    st.subheader(f"‘{query}’ 서울 도서관 검색 결과")
    progress = st.empty()
    filter_panel = st.empty()
    summary = st.empty()
    results = st.empty()

    if new_query:
        st.session_state.pop("seoul_catalog_result", None)
        st.session_state["available_only"] = True
        st.session_state["visible_count"] = RESULT_PAGE_SIZE
        filter_panel.caption("대출 가능한 도서만 표시 중")
        run_combined_search(new_query, progress, summary, results)
        saved_result = st.session_state["seoul_catalog_result"]

    query, books, total, checked_at, statuses = saved_result
    render_region_status(progress, statuses)
    st.session_state.setdefault("available_only", True)
    st.session_state.setdefault("visible_count", RESULT_PAGE_SIZE)
    if books:
        available_only = filter_panel.checkbox("대출 가능한 도서만 보기", key="available_only")
    else:
        available_only = True
        filter_panel.empty()
    limit = st.session_state["visible_count"]
    shown_count = render_books(summary, results, books, total, available_only, limit=limit)
    if shown_count > limit:
        if st.button(f"{min(RESULT_PAGE_SIZE, shown_count - limit)}건 더 보기"):
            st.session_state["visible_count"] += RESULT_PAGE_SIZE
            st.rerun()
    st.caption(f"확인 시각 {checked_at:%Y-%m-%d %H:%M:%S} (한국시간) · 대출 상태는 바뀔 수 있습니다.")
    st.caption("거리 기준: 수서역 직선거리(근사치) · 좌표 자료: [서울도서관](https://lib.seoul.go.kr/slibsrch/main), [전국도서관표준데이터](https://www.data.go.kr/data/15013109/standard.do), [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)")
    st.link_button("서울시 도서관 자료 통합검색에서 확인", SOURCE_URL)
