"""BookToss public catalog search."""

from datetime import datetime, timedelta, timezone
from base64 import b64encode
from html import escape
from math import cos, radians
from pathlib import Path
from time import monotonic
from urllib.parse import quote

import streamlit as st

from seoul_catalog import SOURCE_URL
from search_jobs import SEARCH_RADII, GYEONGGI_REGIONS, SEARCH_FIELDS, SearchJobs, targets_for_origin
from library_directory import NEARBY_RADIUS_KM, distance_km
import national_catalog
import regional_catalog
import multi_search
import search_health
from personal import render_personal
from results_view import loan_class, publication_year, map_links, render_band_content, deduplicate
import visit_info
from origin_filter import group_options, initial
from station_directory import (
    STATIONS, DEFAULT_STATION_LABEL, STATION_REGIONS, DEFAULT_STATION_REGION, build_origins,
)
from location_control import location_button, location_error_message, read_position

KST = timezone(timedelta(hours=9))
RESULT_PAGE_SIZE = 100
ORIGINS, ORIGINS_BY_REGION = build_origins(national_catalog.LIBRARIES)


@st.cache_resource(max_entries=1)
def search_manager(implementation_id):
    # A reloaded SearchJobs class must not reuse an older worker instance.
    return SearchJobs()


def direction_from_origin(location, origin):
    if not location or not origin or (location["lat"], location["lon"]) == (origin["lat"], origin["lon"]):
        return None
    north = location["lat"] - origin["lat"]
    east = (location["lon"] - origin["lon"]) * cos(radians((location["lat"] + origin["lat"]) / 2))
    if abs(north) >= abs(east):
        return ("↑", "북쪽") if north >= 0 else ("↓", "남쪽")
    return ("→", "동쪽") if east >= 0 else ("←", "서쪽")


def book_card(book, region):
    title = escape(book["title"])
    author = escape(book["author"] or "")
    if year := publication_year(book):
        author = f"{author} · {year}년" if author else f"{year}년"
    library_name = book["library"] or "소장관 미제공"
    branch = book.get("branch")
    canonical_name = branch["name"] if branch else library_name
    library = escape(canonical_name)
    distance = book.get("distance_km")
    direction = book.get("direction")
    if distance is not None and direction:
        arrow, compass = direction
        distance_line = (
            f'<span class="bt-distance" aria-label="{compass}, {distance:.1f}km">'
            f'<span aria-hidden="true">{arrow}</span> {compass} · {distance:.1f}km</span>'
        )
    elif distance is not None:
        distance_line = f'<span class="bt-distance">{distance:.1f}km</span>'
    else:
        distance_line = '<span class="bt-distance">거리 정보 없음</span>'
    room = escape(book["room"] or "")
    call_number = escape(book["call_number"] or "")
    status = book["status"]
    availability = loan_class(status)
    cover = ""
    if book["cover_url"]:
        cover = f'<img class="bt-cover-image" src="{escape(book["cover_url"])}" alt="" loading="lazy" decoding="async">'
    author_line = f'<p class="bt-author">{author}</p>' if author else ""
    call_number_line = f'<p class="bt-library-detail">청구기호 {call_number}</p>' if call_number else ""
    links = []
    if book["detail_url"]:
        links.append(f'<a href="{escape(book["detail_url"])}" target="_blank" rel="noopener">도서 상세</a>')
    if book["library"] and "," not in book["library"]:
        province = "경기" if region in GYEONGGI_REGIONS else "서울"
        location_text = f"{province} {region} {canonical_name}" if region not in ("대전광역시", "부산광역시") else f"{region} {canonical_name}"
        if branch and branch.get("area"):
            location_text = f'{branch["area"]} {branch["district"]} {canonical_name}'
        location = quote(location_text, safe="")
        links.append(f'<a href="https://map.naver.com/p/search/{location}" target="_blank" rel="noopener">네이버 지도에서 위치 보기</a>')
    links.extend(map_links(branch))
    if branch and branch.get("url"):
        links.append(f'<a href="{escape(branch["url"])}" target="_blank" rel="noopener">도서관 홈페이지</a>')
    room_line = f'<p class="bt-library-detail">{room}</p>' if room else ""
    source_line = f'<p class="bt-library-detail">{escape(region)}</p>'
    branch_line = ""
    if branch:
        address = escape(branch.get("address", ""))
        if address:
            branch_line = f'<p class="bt-library-detail">{address}</p>'
        branch_line += visit_info.visit_html(branch)
    actions = f'<div class="bt-actions">{"".join(links)}</div>' if links else ""
    return f"""
    <article class="bt-card">
        <div class="bt-cover" aria-hidden="true"><span>표지 없음</span>{cover}</div>
        <div class="bt-card-body">
            <h3>{title}</h3>
            {author_line}
        </div>
        <aside class="bt-library-panel" aria-label="도서관 정보">
            <span class="bt-library-label">소장 도서관</span>
            <h4>{library}</h4>
            {distance_line}{room_line}{call_number_line}{source_line}{branch_line}
            <span class="bt-status bt-{availability}">{escape(status)}</span>
            {actions}
        </aside>
    </article>"""


st.set_page_config(page_title="BookToss · 가까운 도서관에서 책 찾기", page_icon="📚", layout="wide")
st.html(Path(__file__).with_name("catalog.css"))


def service_icon(filename):
    icon = Path(__file__).with_name("assets") / "icons" / filename
    return "data:image/svg+xml;base64," + b64encode(icon.read_bytes()).decode("ascii")


def create_statuses(targets):
    return {
        region: {"expected": sum(target["region"] == region for target in targets),
                 "completed": 0, "count": 0, "available": 0, "unknown": 0, "errors": []}
        for region in dict.fromkeys(target["region"] for target in targets)
    }


def render_region_status(panel, statuses, active_targets, targets, radius):
    active_regions = {target["region"] for target in targets if target["id"] in active_targets}
    cards = []
    for region, state in statuses.items():
        finished = state["completed"] == state["expected"]
        if not finished and region not in active_regions:
            css, icon, label = "waiting", "–", "대기 중"
        elif not finished:
            css, icon, label = "running", "", "검색 중"
        elif len(state["errors"]) == state["expected"] and not state["count"]:
            css, icon, label = "error", "!", "응답 미확인"
        elif state["errors"]:
            css, icon, label = "partial", "!", "일부 미확인"
        else:
            css, icon, label = "success", "✓", "완료"
        detail = f'{radius}km 이내 {state["count"]:,}건'
        if region != national_catalog.TARGET["region"]:
            detail += f' · 대출 가능 {state["available"]:,}건'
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
    panel.progress(completed / len(targets))
    st.html(f"""
        <section class="bt-search-progress" aria-label="지역별 검색 상태" role="status">
            <div class="bt-progress-heading"><strong>지역별 도서관 검색 상태</strong><span>{completed} / {len(targets)}개 검색원 처리</span></div>
            <ul class="bt-search-sources" tabindex="0" aria-label="{len(statuses)}개 지역 검색 상태 목록">{"".join(cards)}</ul>
        </section>
    """)


def render_band(books, lower, upper, available_only, searching, mode, sort):
    band = [book for book in books if lower < book["distance_km"] <= upper]
    shown = [book for book in band if loan_class(book["status"]) == "available"] if available_only else band
    label = f"{lower}km 초과 ~ {upper}km 이내" if lower > 0 else f"{upper}km 이내"
    limits = st.session_state["band_limits"]
    limit = limits.get(upper, RESULT_PAGE_SIZE)
    st.markdown(f"**{label}** · {len(shown):,}건")
    if shown:
        units = render_band_content(shown, origin, upper, mode, sort, book_card, limit)
        if units > limit and st.button(f"{min(RESULT_PAGE_SIZE, units - limit)}건 더 보기", key=f"more_{upper}"):
            limits[upper] = limit + RESULT_PAGE_SIZE
            st.rerun()
    elif searching:
        st.info("도서관의 응답을 기다리고 있습니다.")
    elif not band:
        st.info("이 거리에서 확인된 도서가 없습니다. 지역별 검색 상태를 확인해 주세요.")
    else:
        st.info("대출 가능한 도서를 찾지 못했습니다. 체크를 해제하면 다른 대출 상태의 도서도 볼 수 있습니다.")


def collect_results(updates, targets, origin, radius, active_targets):
    books = []
    total = 0
    received = 0
    statuses = create_statuses(targets)
    for update in updates:
        target = update.target
        state = statuses[target["region"]]
        state["completed"] += int(target["id"] not in active_targets)
        if update.error:
            state["errors"].append((target["name"], update.error))
        if not update.error or update.books:
            total += update.total
            received += len(update.books)
            for book in update.books:
                distance = distance_km(book.get("branch"), origin)
                if distance is None or distance > radius:
                    continue
                books.append({**book, "distance_km": distance,
                              "direction": direction_from_origin(book.get("branch"), origin)})
                state["count"] += 1
                state["available"] += loan_class(book["status"]) == "available"
                state["unknown"] += loan_class(book["status"]) == "unknown"
    books.sort(key=lambda book: (book["distance_km"], book["title"].casefold()))
    return deduplicate(books), total, received, statuses


# Results from the previous expandable search session cannot be used here.
if "active_jobs" in st.session_state:
    for key in ("active_jobs", "active_query", "search_started"):
        st.session_state.pop(key, None)


def choose_station():
    st.session_state.pop("current_location", None)
    st.session_state.pop("location_error", None)
    st.session_state["origin_changed"] = True


def choose_initial():
    st.session_state["station_choice"] = None
    choose_station()


def choose_region():
    if st.session_state["station_region"] is None:
        st.session_state["station_region"] = DEFAULT_STATION_REGION
    st.session_state["station_initial"] = None
    choose_initial()


location_changed = st.session_state.pop("origin_changed", False)
if "station_choice" not in st.session_state or (st.session_state["station_choice"] not in ORIGINS and st.session_state["station_choice"] is not None):
    st.session_state["station_choice"] = None if st.session_state.get("current_location") else DEFAULT_STATION_LABEL
if not st.session_state.get("current_location") and st.session_state.get("station_region") not in ORIGINS_BY_REGION:
    st.session_state["station_region"] = STATION_REGIONS.get(st.session_state["station_choice"], DEFAULT_STATION_REGION)
with st.sidebar:
    event = render_personal(ORIGINS, st.session_state["station_choice"], st.session_state.get("current_location"),
                            st.session_state.get("active_query"), st.session_state.get("active_search_field", "all")) or {}
if event.get("kind") in ("origin", "gps"):
    label = event.get("label")
    row = ORIGINS.get(label)
    st.session_state["station_choice"] = label
    st.session_state["station_region"] = (STATION_REGIONS.get(label) or row["area"]) if row else None
    st.session_state["station_initial"] = initial(row["name"]) if row else None
    st.session_state["current_location"] = event.get("position")
    st.session_state.pop("location_error", None)
    st.session_state["origin_changed"] = True
    st.rerun()
if event.get("kind") == "search":
    st.session_state["book_input"] = event["query"]
    st.session_state["search_field"] = event["field"]
if location_changed:
    st.session_state.pop("multi_jobs", None)
with st.sidebar:
    st.subheader("검색 위치")
    location_column, region_column = st.container(), st.container()
    with location_column:
        button_label = "📍 다시 시도" if st.session_state.get("location_error") else "📍 현재 위치 사용"
        location_event = location_button(key="location_button", data=button_label, on_location_change=lambda: None).location
    if location_event:
        position = read_position(location_event)
        if position is not None:
            position["checked_at"] = datetime.now(KST).strftime("%m/%d %H:%M:%S")
            st.session_state["current_location"] = position
            st.session_state["station_region"] = None
            st.session_state["station_initial"] = None
            st.session_state["station_choice"] = None
            st.session_state.pop("location_error", None)
            st.session_state["origin_changed"] = True
        else:
            st.session_state["location_error"] = location_error_message(location_event)
        st.rerun()
    with region_column:
        st.selectbox("지역", options=list(ORIGINS_BY_REGION), index=None,
                     key="station_region", placeholder="지역 선택", on_change=choose_region)
    region_labels = ORIGINS_BY_REGION.get(st.session_state["station_region"], [])
    groups = group_options(region_labels, ORIGINS)
    if "station_initial" not in st.session_state:
        selected = ORIGINS.get(st.session_state["station_choice"])
        st.session_state["station_initial"] = initial(selected["name"]) if selected else None
    letter = st.pills("역·도서관 이름의 첫 글자", [*groups, "전체"], key="station_initial",
                      on_change=choose_initial, disabled=not groups)
    station_options = region_labels if letter == "전체" else groups.get(letter, [])
    if st.session_state["station_choice"] not in station_options:
        st.session_state["station_choice"] = None
    st.selectbox("기준 역 또는 도서관", options=station_options, index=None, key="station_choice",
                 disabled=not station_options, on_change=choose_station,
                 placeholder="역, 시군구, 읍면 또는 도서관 검색" if station_options else "먼저 첫 글자나 전체를 선택하세요")

current_location = st.session_state.get("current_location")
station = ORIGINS.get(st.session_state["station_choice"])
origin = current_location or station

error = st.session_state.get("location_error")
if error:
    fallback = "이전에 확인한 위치" if current_location else station["name"] if station else None
    st.warning(error + (f" 검색 기준은 {fallback}입니다." if fallback else " 역이나 도서관을 선택해 주세요."))
if current_location:
    origin_label = "이전에 확인한 위치" if error else current_location.get("saved_name", "현재 위치")
    nearest = min(STATIONS.values(), key=lambda item: distance_km(item, origin))
    if distance_km(nearest, origin) > 5:
        nearest = min([nearest, *national_catalog.LIBRARIES], key=lambda item: distance_km(item, origin))
    km = distance_km(nearest, origin)
    distance = f"{km * 1000:.0f}m" if km < 1 else f"{km:.1f}km"
    area = " ".join(nearest["address"].split()[:2])
    accuracy = origin.get("accuracy")
    precision = f"정확도 ±{accuracy:,.0f}m" if accuracy else "정확도 정보 없음"
    point = f"{origin['lat']:.6f}/{origin['lon']:.6f}"
    map_url = f"https://www.openstreetmap.org/#map=17/{point}"
    st.markdown(f"**📍 {origin_label} · {nearest['name']}({area})에서 직선 {distance}**  "
                f"\n{precision} · {origin.get('checked_at', '')} 확인 (한국 시간) · [지도에서 확인]({map_url})")
    if accuracy and accuracy >= 1000:
        st.warning("위치 오차가 커서 주변 도서관이 실제와 다를 수 있어요. 가까운 역을 선택해 보세요.")
elif station:
    origin_label = f'{station["district"]} {station["name"]}' if "district" in station else station["name"]
scope_note = st.sidebar.empty()
if not origin:
    if letter:
        scope_note.caption(f"{st.session_state['station_region']} · {letter} · 역과 도서관 {len(station_options):,}곳")
    else:
        scope_note.caption("예시 · 기린도서관은 ㄱ, 수서역은 ㅅ을 선택하세요. 시군구·읍면으로 찾으려면 전체를 선택하세요.")
    st.session_state.pop("radius_jobs", None)

near_gimhae = origin and any(distance_km(r, origin) <= SEARCH_RADII[-1]
                              for r in regional_catalog.BRANCHES["김해시"].values())
with st.container(key="topbar"):
    st.html('<header class="bt-compact"><h1>BookToss</h1></header>')
    with st.form("catalog-search", border=False):
        include_http = bool(near_gimhae and st.checkbox(
            "김해시 통합검색 포함 (검색어와 도서관 코드가 암호화되지 않은 HTTP로 전송됩니다)",
            key="gimhae_opt_in"))
        field_column, input_column, button_column = st.columns([1.5, 5.5, 1.4], vertical_alignment="bottom")
        with field_column:
            search_field = st.selectbox("검색 조건", options=list(SEARCH_FIELDS), format_func=SEARCH_FIELDS.get,
                                        label_visibility="collapsed", key="search_field", placeholder="검색 조건")
        with input_column:
            title = st.text_input("책 검색", key="book_input", placeholder="검색어를 입력하세요", max_chars=160, label_visibility="collapsed")
        with button_column:
            submitted = st.form_submit_button("검색", type="primary", use_container_width=True, disabled=origin is None)

submitted = submitted or event.get("kind") == "search"
with st.expander("여러 책을 함께 소장한 도서관 찾기"):
    with st.form("multi_search", border=False):
        entries = st.text_area("책 제목을 한 줄에 하나씩 입력하세요", placeholder="채식주의자\n소년이 온다",
                               max_chars=482, height=100, help="서로 다른 제목을 2~3개 입력하세요.")
        multi_radius = st.radio("검색 반경", SEARCH_RADII, horizontal=True, format_func=lambda r: f"{r}km")
        multi_submit = st.form_submit_button("공통 소장관 찾기", disabled=not origin)
example = False
if not st.session_state.get("search_started") and not submitted:
    st.html("""
<header class="bt-hero">
    <div class="bt-copy">
        <h1>읽고 싶은 책, <wbr>한곳에 다 있을까요?</h1>
        <p>내 주변이나 퇴근길 역 근처 도서관의 대출 가능 여부를 확인하세요.</p>
        <p>제목을 두세 개 넣으면 한곳에서 모두 빌릴 수 있는지도 보여드려요.</p>
    </div>
    <div class="bt-art" aria-hidden="true">
        <span class="bt-orbit"></span>
        <span class="bt-pin"></span>
        <span class="bt-book bt-top"></span>
        <span class="bt-book bt-base"></span>
    </div>
</header>
""")
    example = st.button("『채식주의자』와 『소년이 온다』 함께 찾아보기 · 5km",
                        key="sample_books", disabled=not origin, use_container_width=True)
if event.get("kind") == "multi" or multi_submit or example:
    names = ["채식주의자", "소년이 온다"] if example else event.get("queries", entries.splitlines())
    if example:
        multi_radius = NEARBY_RADIUS_KM
    if not origin:
        st.info("먼저 검색 기준 위치를 선택해 주세요.")
    elif multi_search.start(search_manager(id(SearchJobs)), names, origin, multi_radius, include_http):
        st.rerun()

if submitted and title.strip():
    st.session_state["search_started"] = True
if not st.session_state.get("search_started"):
    st.html(Path(__file__).with_name("search-flow.html"))
    with st.sidebar.expander("검색 방식과 데이터 출처"):
        st.html(f'''
<section class="bt-services" aria-labelledby="bt-services-title">
  <h2 id="bt-services-title">검색 기술과 운영 환경</h2>
  <p class="bt-services-intro">검색 화면을 구성하고 도서 정보를 가져오는 구성요소와 배포 환경</p>
  <h3>검색 앱</h3>
  <ul class="bt-service-grid bt-service-grid-tech">
    <li class="bt-service-card"><img src="{service_icon("python.svg")}" alt="" aria-hidden="true"><h4>Python</h4><p class="bt-service-type">프로그래밍 언어</p><p>검색 요청과 결과 처리 로직 작성</p></li>
    <li class="bt-service-card"><img src="{service_icon("streamlit.svg")}" alt="" aria-hidden="true"><h4>Streamlit</h4><p class="bt-service-type">웹 앱 프레임워크</p><p>Python 기반 검색 화면 구성</p></li>
    <li class="bt-service-card"><img src="{service_icon("http.svg")}" alt="" aria-hidden="true"><h4>Requests</h4><p class="bt-service-type">HTTP 클라이언트 라이브러리</p><p>도서관 검색 요청</p></li>
    <li class="bt-service-card"><img src="{service_icon("html.svg")}" alt="" aria-hidden="true"><h4>ElementTree · Beautiful Soup</h4><p class="bt-service-type">XML·HTML 파서</p><p>전국 검색 결과 처리</p></li>
  </ul>
  <h3>배포와 운영</h3>
  <ul class="bt-service-grid bt-service-grid-ops">
    <li class="bt-service-card"><img src="{service_icon("streamlit.svg")}" alt="" aria-hidden="true"><h4><a href="https://booktoss.streamlit.app" target="_blank" rel="noopener">Streamlit Community Cloud</a></h4><p class="bt-service-type">앱 호스팅·자동 배포 플랫폼</p><p><code>main/app.py</code> 실행 및 변경사항 자동 반영</p></li>
    <li class="bt-service-card"><img src="{service_icon("github.svg")}" alt="" aria-hidden="true"><h4><a href="https://github.com/bookseal/Booktoss" target="_blank" rel="noopener">GitHub</a></h4><p class="bt-service-type">코드 저장소·리뷰 플랫폼</p><p>소스 이력·PR 리뷰·<code>main</code> 브랜치 관리</p></li>
    <li class="bt-service-card"><img src="{service_icon("cloud.svg")}" alt="" aria-hidden="true"><h4>Oracle Cloud</h4><p class="bt-service-type">이전 데모 클라우드 인프라</p><p>k3s 기반 이전 실행 환경 · 현재 데모 중단</p></li>
    <li class="bt-service-card"><img src="{service_icon("nginx.svg")}" alt="" aria-hidden="true"><h4>NGINX</h4><p class="bt-service-type">역방향 프록시</p><p>이전 데모 HTTPS 요청 전달</p></li>
    <li class="bt-service-card"><img src="{service_icon("ssl.svg")}" alt="" aria-hidden="true"><h4>SSL 자동화</h4><p class="bt-service-type">TLS 인증서 자동화</p><p>이전 데모 인증서 발급과 갱신</p></li>
  </ul>
  <p class="bt-service-note">검색 흐름: 국가자료종합목록과 지역별 도서관 검색 · 직선 5km부터 최대 15km까지 검색 · 가까운 순으로 정렬 · 지역별 결과 60초, 전국 소장 목록 최대 5분 재사용</p>
  <p class="bt-service-legacy">주소 위치를 기준으로 계산한 대략적인 직선거리입니다. 일부 지점은 주소·지도 자료상 위치가 근사치일 수 있습니다. 좌표 자료: <a href="https://library.busan.go.kr/portal/module/libraryInfo/index.do?menu_idx=73&amp;lib_cate_code=0001">부산광역시 도서관포털</a> · <a href="https://www.data.go.kr/data/15093755/fileData.do" target="_blank" rel="noopener">국가철도공단</a> · <a href="https://lib.seoul.go.kr/slibsrch/main" target="_blank" rel="noopener">서울도서관</a> · <a href="https://www.data.go.kr/data/15013109/standard.do" target="_blank" rel="noopener">전국도서관표준데이터</a> · <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a> · <a href="https://www.u-library.kr/libGuide/list/1" target="_blank" rel="noopener">대전공공도서관</a> · <a href="https://lib.nyj.kr/intro/40220/contents.do" target="_blank" rel="noopener">남양주시 스마트도서관</a>.</p>
  <p class="bt-service-legacy">이전 데모 주소: <a href="https://booktoss.bit-habit.com" target="_blank" rel="noopener">booktoss.bit-habit.com</a> · 현재 중단 안내</p>
</section>
''')

new_query = title.strip() if submitted else ""
new_search_field = search_field if submitted else st.session_state.get("active_search_field", "all")
if submitted and not new_query:
    st.warning("제목, 저자 또는 ISBN을 입력해 주세요.")
if not new_query and location_changed:
    new_query = st.session_state.get("active_query", "")
    new_search_field = st.session_state.get("active_search_field", "all")

def request_band(query, field, radius, previous):
    allow_http = st.session_state.get("search_http", False) if previous else include_http
    extra = targets_for_origin(origin, radius, previous, include_http=allow_http)
    if not extra:
        return True, None
    job = search_manager(id(SearchJobs)).get_or_start(query, extra, field)
    if job is None:
        st.warning("검색 대기열이 가득 찼습니다. 잠시 뒤 다시 검색해 주세요.")
    return job is not None, job


if new_query and origin:
    accepted, job = request_band(new_query, new_search_field, NEARBY_RADIUS_KM, ())
    if accepted:
        st.session_state.pop("multi_jobs", None)
        st.session_state["search_http"] = include_http
        st.session_state["active_query"] = new_query
        st.session_state["active_search_field"] = new_search_field
        st.session_state["radius_jobs"] = {NEARBY_RADIUS_KM: job}
        st.session_state["available_only"] = not (job and national_catalog.TARGET in job.targets)
        st.session_state["band_limits"] = {}
        if submitted:
            st.rerun()
    elif location_changed:
        st.session_state.pop("radius_jobs", None)

jobs = st.session_state.get("radius_jobs", {})
multi = st.session_state.get("multi_jobs")
radius = multi[1] if multi else max(jobs, default=NEARBY_RADIUS_KM)
targets = tuple(target for batch in jobs.values() if batch for target in batch.targets)
if origin:
    if multi:
        scope_targets = multi[0][0].targets
    elif jobs:
        scope_targets = targets
    else:
        scope_targets = targets_for_origin(origin, include_http=include_http)
    regions = tuple(dict.fromkeys(target["region"] for target in scope_targets))
    region_text = " · ".join(regions) or "연결된 도서관 없음"
    scope_note.caption(f"기준 위치: {origin_label} · 직선 {radius}km 이내 검색: {region_text}")

query = st.session_state.get("active_query")
if origin:
    portals = regional_catalog.nearby_portals(origin, radius)
    if portals:
        with st.expander("지역 통합도서관에서 직접 찾기"):
            st.caption("주변 도서관이 속한 지역의 공식 사이트입니다. 각 사이트의 검색 범위는 다를 수 있습니다.")
            st.html("<br>".join(
                f'<a href="{escape(p["url"])}" target="_blank" rel="noopener">{escape(regional_catalog.portal_label(p))}</a>'
                for p in portals))

if origin and multi:
    multi_search.render(multi[0], origin, radius, book_card)

if query and origin and jobs:
    job = jobs[radius]
    was_running = job is not None and job.snapshot()[3] is None

    @st.fragment(run_every=1 if was_running else None)
    def search_results():
        field = st.session_state["active_search_field"]
        st.subheader(f"‘{query}’ 도서관 검색 결과 · {SEARCH_FIELDS[field]}")
        updates = []
        started = checked_at = None
        active_targets = set()
        searching = False
        for batch in jobs.values():
            if batch is None:
                continue
            rows, started, first_result, finished, checked_at, active_targets = batch.snapshot()
            updates.extend(rows)
            searching = finished is None
        if was_running and not searching:
            st.rerun()
        books, total, received, statuses = collect_results(updates, targets, origin, radius, active_targets)
        if targets:
            render_region_status(st.empty(), statuses, active_targets, targets, radius)
        else:
            st.info(f"{radius}km 이내에 연결된 도서관이 없습니다.")
        if job and started is not None:
            elapsed = (finished or monotonic()) - started
            first_label = f" · 첫 수신 {first_result - started:.1f}초" if first_result is not None else ""
            st.caption(f"{radius}km {'검색 중' if searching else '검색 종료'} · {elapsed:.1f}초{first_label}")
        elif searching:
            st.caption("검색 요청 대기 중입니다.")
        elif targets:
            st.caption(f"{radius}km 검색 종료 · 기존 검색 결과에서 거리를 다시 확인했습니다.")
        if national_catalog.TARGET in targets:
            st.caption("국가자료종합목록은 검색 상위 3개 작품에서 최대 6개 판본의 소장관을 확인합니다. 대출 가능 여부는 각 도서관에서 확인해 주세요.")
        if any("portal" in t for t in targets):
            st.caption("지역 통합검색은 검색원마다 첫 페이지를 확인합니다. 인제군·세종·울산 동구의 전체 검색은 서명을 기준으로 합니다.")
        national_only = targets == (national_catalog.TARGET,)
        available_only = False if national_only else st.checkbox("대출 가능한 도서만 보기", key="available_only")
        if not searching and any(u.error for u in updates):
            for reason in dict.fromkeys(u.error for u in updates if u.error and "portal" in u.target):
                affected = dict.fromkeys(u.target["region"] for u in updates
                                         if "portal" in u.target and u.error == reason)
                st.warning(f"{', '.join(affected)} · {reason} — 결과에 포함되지 않았습니다. 아래 직접 검색을 이용해 주세요.")
            if any(u.error and "portal" not in u.target for u in updates):
                st.warning("응답하지 않은 검색원이 있습니다. 검색을 다시 누르거나 공식 사이트에서 확인해 주세요.")
            st.link_button("오류 제보하기 · GitHub", search_health.issue_url(updates))
            st.caption("검색원과 오류 유형만 초안에 포함됩니다. GitHub에서 내용을 확인하고 공개 등록할 수 있어요.")
        # Give users a client-side route even while the cloud host is waiting.
        failed = {u.target.get("portal") for u in updates if u.error}
        for local in regional_catalog.nearby_targets(origin, radius, (), include_http=True):
            if local["portal"] in failed or local["portal"] in ("세종시 도서관포털", "김해시"):
                note = " (HTTP · 검색어 암호화 안 됨)" if local["url"].startswith("http:") else ""
                st.link_button(f'{local["region"]}에서 직접 검색{note}',
                               regional_catalog.search_url(local, query, field))
        counts = f"{received:,}건 수신" if national_catalog.TARGET in targets else f"검색 결과 {total:,}건 중 {received:,}건 수신"
        st.caption(f"{counts} · {radius}km 이내 {len(books):,}건 · 기준 위치 {origin_label}")
        if available_only and any(b["catalog_source"] == "kolisnet" for b in books):
            st.info("대출 가능한 도서만 보기 체크를 해제하면 전국 소장 자료도 볼 수 있어요.")
        left, right = st.columns([3, 2])
        mode = left.radio("결과 보기", ["목록", "도서관별", "지도"], horizontal=True, key="result_mode")
        sort = right.selectbox("정렬", ["거리순", "대출 가능순", "출판연도순"], key="result_sort")
        if mode == "지도" and available_only:
            st.caption("대출 가능한 도서만 표시 중입니다. 다른 상태도 보려면 위 필터를 해제하세요.")
        if sort == "출판연도순":
            st.caption("발행년을 확인한 최신 자료부터 보여줍니다. 연도 미상은 마지막에 표시됩니다.")
        lower = -1
        for upper in (jobs if mode == "목록" and sort == "거리순" else [radius]):
            render_band(books, lower, upper, available_only, searching and upper == radius, mode, sort)
            lower = upper
        if not searching and radius < SEARCH_RADII[-1]:
            next_radius = SEARCH_RADII[len(jobs)]
            if not books:
                st.info(f"가까운 곳에서 찾지 못했어요. {next_radius}km까지 넓혀 볼까요?")
            if st.button(f"{next_radius}km까지 검색", use_container_width=True):
                accepted, extra = request_band(query, field, next_radius, targets)
                if accepted:
                    jobs[next_radius] = extra
                    st.rerun()
        if national_catalog.TARGET in targets and not searching:
            nearby = sorted((distance_km(r, origin), r["name"], r["url"])
                            for r in national_catalog.nearby_branches(origin, radius)
                            if r["url"] and distance_km(r, origin) <= radius)
            if nearby:
                with st.expander("가까운 도서관 홈페이지에서 직접 확인", expanded=not books):
                    st.html("<br>".join(f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(name)}</a> · {km:.1f}km'
                                        for km, name, url in nearby[:12]))
        if checked_at:
            st.caption(f"최근 확인 시각 {checked_at.astimezone(KST):%Y-%m-%d %H:%M:%S} (한국시간) · 대출 상태는 바뀔 수 있습니다.")
        st.caption(f"거리 기준: {origin_label} 직선 {radius}km · 좌표 자료: [부산광역시 도서관포털](https://library.busan.go.kr/portal/module/libraryInfo/index.do?menu_idx=73&lib_cate_code=0001) · [국가철도공단](https://www.data.go.kr/data/15093755/fileData.do), [서울도서관](https://lib.seoul.go.kr/slibsrch/main), [전국도서관표준데이터](https://www.data.go.kr/data/15013109/standard.do), [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [대전공공도서관](https://www.u-library.kr/libGuide/list/1), [남양주시 스마트도서관](https://lib.nyj.kr/intro/40220/contents.do)")
        if national_catalog.TARGET in targets:
            st.link_button("국가자료종합목록에서 전체 검색 결과 보기", national_catalog.search_url(query, field))
        if "대구광역시" in regions:
            st.link_button("대구광역시 통합도서관에서 확인", "https://library.daegu.go.kr/dgulib/index.do")
        if "부산광역시" in regions:
            st.link_button("부산광역시 도서관포털에서 확인", "https://library.busan.go.kr/portal/intro/search/indexForAllDetail.do?menu_idx=12")
        elif any(target.get("provider", "seoul") == "seoul" for target in targets):
            st.link_button("서울시 도서관 자료 통합검색에서 확인", SOURCE_URL)

    search_results()

if origin and (jobs or multi):
    with st.expander("희망도서 신청 · 상호대차"):
        nearby_rows = [r for r in national_catalog.LIBRARIES if distance_km(r, origin) <= radius]
        visit_info.render_services(sorted(nearby_rows, key=lambda r: distance_km(r, origin)))

with st.sidebar.expander("앱 설치 · 검색 서비스 상태"):
    st.link_button("홈 화면에 BookToss 추가", "https://bookseal.github.io/Booktoss/app/")
    st.caption("설치 페이지에서 홈 화면에 추가를 눌러 주세요. 도서 검색에는 인터넷이 필요합니다.")
    stats = search_health.snapshot()
    if stats:
        st.caption("서버 시작 이후 검색원별 집계입니다. 빈 결과는 검색원이 성공적으로 0건을 반환한 횟수입니다. 검색어·좌표는 집계하지 않습니다.")
        st.dataframe(stats, hide_index=True)
    st.link_button("도서관 정보 수정 제안", "https://github.com/bookseal/Booktoss/issues/new")
