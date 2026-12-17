"""BookToss public catalog search."""

from datetime import datetime, timedelta, timezone
from base64 import b64encode
from html import escape
import json
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
from urllib.parse import quote

import streamlit as st

from catalogs import REGIONS, search_books, source_url
from gangnam import CatalogError

KST = timezone(timedelta(hours=9))
LIBRARIES = json.loads(Path(__file__).with_name("library_locations.json").read_text(encoding="utf-8"))
LIBRARY_ALIASES = {
    "논현문화마루(별관)": "논현문화마루도서관(별관)",
    "대치1작은도서관": "대치1동작은도서관",
}
LIBRARY_COORDINATES = json.loads(
    Path(__file__).with_name("library_coordinates.json").read_text(encoding="utf-8")
)
STATION = LIBRARY_COORDINATES["station"]
COORDINATES_BY_NORMALIZED_NAME = {
    region: {"".join(name.split()): coordinates for name, coordinates in libraries.items()}
    for region, libraries in LIBRARY_COORDINATES["libraries"].items()
}


@st.cache_resource
def catalog_gate():
    return Lock(), {"next_request": 0.0}


@st.cache_data(ttl=60, max_entries=128, show_spinner=False)
def lookup(region, query, page):
    lock, state = catalog_gate()
    if not lock.acquire(blocking=False):
        raise CatalogError("다른 검색이 진행 중입니다. 잠시 뒤 다시 검색해 주세요.")
    try:
        delay = state["next_request"] - monotonic()
        if delay > 0:
            sleep(delay)
        try:
            books, total = search_books(region, query, page)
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


def book_card(book, region):
    title = escape(book["title"])
    author = escape(book["author"] or "")
    library_name = "".join((book["library"] or "").split())
    canonical_name = LIBRARY_ALIASES.get(library_name, library_name)
    library = escape(canonical_name or "소장관 확인 불가")
    branch = LIBRARIES.get(canonical_name)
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
    if book["library"]:
        location = quote(f"서울 {region} {canonical_name}", safe="")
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
            <div class="bt-location"><strong>{library}</strong>{distance_line}{room_line}{call_number_line}</div>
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


def straight_line_distance_km(region, library_name):
    aliases = LIBRARY_ALIASES
    canonical_name = aliases.get("".join((library_name or "").split()), "".join((library_name or "").split()))
    coordinates = COORDINATES_BY_NORMALIZED_NAME.get(region, {}).get(canonical_name)
    if not coordinates:
        return None
    from math import asin, cos, radians, sin, sqrt

    lat1, lon1 = radians(STATION["lat"]), radians(STATION["lon"])
    lat2, lon2 = radians(coordinates["lat"]), radians(coordinates["lon"])
    delta_lat, delta_lon = lat2 - lat1, lon2 - lon1
    value = sin(delta_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    return 6371.0088 * 2 * asin(sqrt(value))


def run_combined_search(query):
    books = []
    totals = []
    errors = []
    checked_at = None
    for region in REGIONS:
        try:
            region_books, total, region_checked_at = lookup(region, query, 1)
            checked_at = max(checked_at, region_checked_at) if checked_at else region_checked_at
            totals.append(total if total is not None else len(region_books))
            for book in region_books:
                item = dict(book)
                item["region"] = region
                item["distance_km"] = straight_line_distance_km(region, item["library"])
                books.append(item)
        except CatalogError as error:
            errors.append((region, str(error)))
    books.sort(key=lambda item: (
        item["distance_km"] is None,
        item["distance_km"] if item["distance_km"] is not None else float("inf"),
        item["title"].casefold(),
    ))
    st.session_state["combined_catalog_result"] = query, books, sum(totals), checked_at or datetime.now(KST), errors


st.html("""
<header class="bt-hero">
    <h1>BookToss</h1>
    <p>세 통합도서관에서 찾고 수서역에서 가까운 순서로 보여드려요</p>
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
    search_hint.caption("제목·저자·ISBN으로 검색합니다. 각 통합도서관에서 최대 100건씩 가져와 수서역 기준 직선거리순으로 정렬합니다.")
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
    <li class="bt-service-card"><img src="{service_icon("http.svg")}" alt="" aria-hidden="true"><h4>Requests</h4><p class="bt-service-type">HTTP 클라이언트 라이브러리</p><p>세 통합도서관에 검색 요청 전송</p></li>
    <li class="bt-service-card"><img src="{service_icon("html.svg")}" alt="" aria-hidden="true"><h4>Beautiful Soup</h4><p class="bt-service-type">HTML 파싱 라이브러리</p><p>강남구·송파구 HTML 결과에서 도서 정보 추출</p></li>
  </ul>
  <h3>배포와 운영</h3>
  <ul class="bt-service-grid bt-service-grid-ops">
    <li class="bt-service-card"><img src="{service_icon("streamlit.svg")}" alt="" aria-hidden="true"><h4><a href="https://booktoss.streamlit.app" target="_blank" rel="noopener">Streamlit Community Cloud</a></h4><p class="bt-service-type">앱 호스팅·자동 배포 플랫폼</p><p><code>main/app.py</code> 실행 및 변경사항 자동 반영</p></li>
    <li class="bt-service-card"><img src="{service_icon("github.svg")}" alt="" aria-hidden="true"><h4><a href="https://github.com/bookseal/Booktoss" target="_blank" rel="noopener">GitHub</a></h4><p class="bt-service-type">코드 저장소·리뷰 플랫폼</p><p>소스 이력·PR 리뷰·<code>main</code> 브랜치 관리</p></li>
    <li class="bt-service-card"><img src="{service_icon("cloud.svg")}" alt="" aria-hidden="true"><h4>Oracle Cloud</h4><p class="bt-service-type">이전 데모 클라우드 인프라</p><p>k3s 기반 이전 실행 환경 · 현재 데모 중단</p></li>
    <li class="bt-service-card"><img src="{service_icon("nginx.svg")}" alt="" aria-hidden="true"><h4>NGINX</h4><p class="bt-service-type">역방향 프록시</p><p>이전 데모 HTTPS 요청 전달</p></li>
    <li class="bt-service-card"><img src="{service_icon("ssl.svg")}" alt="" aria-hidden="true"><h4>SSL 자동화</h4><p class="bt-service-type">TLS 인증서 자동화</p><p>이전 데모 인증서 발급과 갱신</p></li>
  </ul>
  <p class="bt-service-note">검색 흐름: 세 통합도서관 검색 · 검색원별 최대 100건 · 수서역 기준 직선거리순 정렬 · 검색 결과 60초 캐시</p>
  <p class="bt-service-legacy">주소 위치를 기준으로 계산한 대략적인 직선거리입니다. 일부 지점은 주소·지도 자료상 위치가 근사치일 수 있습니다. 좌표 자료: <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>.</p>
  <p class="bt-service-legacy">이전 데모 주소: <a href="https://booktoss.bit-habit.com" target="_blank" rel="noopener">booktoss.bit-habit.com</a> · 현재 중단 안내</p>
</section>
''')
else:
    services.empty()

if submitted:
    query = title.strip()
    if not query:
        st.warning("제목, 저자 또는 ISBN을 입력해 주세요.")
    else:
        st.session_state["available_only"] = True
        with st.spinner("강남구·송파구·서초구 통합도서관을 검색하고 가까운 순서로 정렬하고 있어요…"):
            run_combined_search(query)

if "combined_catalog_result" in st.session_state:
    query, books, total, checked_at, errors = st.session_state["combined_catalog_result"]
    st.subheader(f"‘{query}’ 통합도서관 검색 결과")
    for region, message in errors:
        st.warning(f"{region} 검색 결과를 가져오지 못했습니다: {message}")
        st.link_button(f"{region} 통합도서관에서 직접 검색", source_url(region, query))
    if not books:
        st.info("검색 결과가 없습니다.")
    else:
        available = [book for book in books if loan_class(book["status"]) == "available"]
        st.session_state.setdefault("available_only", True)
        show_available_only = st.checkbox("대출 가능한 도서만 보기", key="available_only")
        shown = available if show_available_only else books
        st.caption(f"검색원별 첫 100건 · 전체 검색 결과 {total:,}건 중 현재 {len(books):,}건을 가져왔습니다. 수서역에서 가까운 순으로 표시합니다. 표시 중 {len(shown):,}건")
        if shown:
            st.html('<section class="bt-results" aria-label="도서 목록">' + "".join(
                book_card(book, book["region"]) for book in shown
            ) + "</section>")
        else:
            st.info("대출 가능한 도서를 찾지 못했습니다. 체크를 해제하면 다른 대출 상태의 도서도 볼 수 있습니다.")

    st.caption(f"확인 시각 {checked_at:%Y-%m-%d %H:%M:%S} (한국시간) · 대출 상태는 바뀔 수 있습니다.")
    st.caption("거리 기준: 수서역 직선거리(근사치) · 좌표 자료: [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)")
    source_columns = st.columns(len(REGIONS))
    for column, region in zip(source_columns, REGIONS):
        column.link_button(f"{region} 원본 검색", source_url(region, query), use_container_width=True)
