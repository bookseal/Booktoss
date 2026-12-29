"""Branch-specific visit details from 전국도서관표준데이터, with conservative KST estimates."""

from collections import defaultdict
from datetime import datetime
from html import escape
import json
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from booktoss.paths import DATA_DIR
from booktoss.locations.library_directory import distance_km

KST = ZoneInfo("Asia/Seoul")
SOURCE = "https://www.data.go.kr/data/15013109/standard.do"
SNAPSHOT = json.loads((DATA_DIR / "visit_data.json").read_text(encoding="utf-8"))
CALENDAR = SNAPSHOT["calendar"]
BY_NAME = defaultdict(list)


def _key(name):
    return re.sub(r"\s+", "", name)


for _row in SNAPSHOT["libraries"]:
    BY_NAME[_key(_row["name"])].append(_row)


def visit_record(branch):
    if not branch or branch.get("lat") is None or branch.get("lon") is None:
        return None
    matches = [r for r in BY_NAME[_key(branch["name"])] if distance_km(r, branch) < 0.1]
    return max(matches, key=lambda r: r["as_of"], default=None)


def schedule(record, now):
    """Do not infer Sunday opening from the public-holiday column."""
    now = now.astimezone(KST)
    weekday = "월화수목금토일"[now.weekday()]
    rules = re.split(r"[+,·]|및", _key(record["closed"]))
    regular = {m[1] for rule in rules if (m := re.fullmatch(r"(?:매주)?([월화수목금토일])(?:요일)?", rule))}
    if weekday in regular or (weekday in "토일" and "주말" in rules):
        return "정기 휴관일"
    if now.year not in CALENDAR["years"]:
        return "오늘 일정 확인 필요"
    if now.date().isoformat() in CALENDAR["holidays"]:
        if any(re.fullmatch("(법정|국가지정)?공휴일", rule) for rule in rules):
            return "공휴일 휴관 예정"
        return "공휴일 일정 확인 필요"
    if weekday == "일":
        return "일요일 일정 확인 필요"
    hours = record["saturday" if weekday == "토" else "weekday"]
    if not hours or any(not re.fullmatch(
        r"(매주)?[월화수목금토일](요일)?|주말|연중무휴|없음|(법정|국가지정|대체)?공휴일|일요일을제외한법정공휴일",
        rule,
    ) for rule in rules):
        return "오늘 일정 확인 필요"
    start, end = hours.split("–")
    clock = now.strftime("%H:%M")
    status = "개관 전" if clock < start else "운영 시간대" if clock < end else "운영 종료"
    return f"오늘 {hours} · {status}"


def visit_html(branch, now=None):
    record = visit_record(branch)
    phone = (record and record["phone"]) or (branch or {}).get("phone", "")
    contact = ""
    if phone and re.fullmatch(r"0[1-9]\d{0,2}-[1-9]\d{2,3}-\d{4}", phone):
        contact = f'<a href="tel:{phone}">{phone}</a>'
    if not record:
        return f'<p class="bt-library-detail">{contact}</p>' if contact else ""
    today = escape(schedule(record, now or datetime.now(KST)))
    hours = " · ".join(f'{label} {record[k]}' for k, label in
                       (("weekday", "평일"), ("saturday", "토"), ("holiday", "공휴일")) if record[k])
    closure = escape(record["closed"].replace("+", " · ") or "미확인")
    return (f'<details class="bt-library-detail"><summary>{today} · 방문 정보</summary>'
            f'{escape(hours)}<br>휴관일 {closure}<br>{contact} '
            f'<a href="{SOURCE}" target="_blank" rel="noopener">자료 기준 {record["as_of"]}</a>'
            '<br>정규 일정 기준입니다. 임시휴관과 자료실별 시간은 방문 전 확인하세요.</details>')


def _homepage(branch):
    for url in ((visit_record(branch) or {}).get("url"), branch.get("url")):
        try:
            parsed = urlsplit(url or "")
            if (parsed.scheme in {"http", "https"} and parsed.hostname and parsed.hostname.endswith(".kr")
                    and not parsed.username and not any(x in url for x in " <>\\\n\r")):
                return url
        except ValueError:
            continue
    return None


def render_services(branches):
    """Offer public instructions without submitting an application."""
    import streamlit as st

    st.markdown("**희망도서 신청**")
    st.caption("가까운 도서관에 없는 책은 구입을 요청할 수 있어요. 홈페이지의 희망도서 메뉴에서 회원 자격과 신청 기간을 확인하세요.")
    sites = {}
    for branch in branches:
        url = _homepage(branch)
        if url:
            sites.setdefault(url, branch["name"])
    if sites:
        selected = st.selectbox("도서관 홈페이지", list(sites), format_func=sites.get,
                                key="visit_homepage", help="홈페이지가 등록된 도서관만 표시합니다.")
        if selected:
            host = urlsplit(selected).hostname
            st.link_button("도서관 홈페이지 열기", selected)
            if host == "library.gangnam.go.kr":
                st.link_button("강남구 희망도서 신청 안내",
                               "https://library.gangnam.go.kr/intro/menu/10011/contents/40002/contents.do")
            elif sites[selected] == "부산도서관":
                st.link_button("부산도서관 비치희망도서 신청 안내",
                               "https://library.busan.go.kr/busanlibrary/html.do?menu_idx=203")
    else:
        st.caption("이 범위에서는 홈페이지를 확인하지 못했어요. 검색 범위를 넓히거나 도서관에 문의하세요.")
    st.markdown("**상호대차**")
    st.caption("다른 도서관의 책을 가까운 곳에서 받으려면 지역 도서관의 상호대차 메뉴를 먼저 확인하세요. "
               "지역 밖 자료는 책바다에서 참여 도서관과 배송비, 소속 도서관 승인 절차를 확인할 수 있어요.")
    st.link_button("책바다 이용 안내", "https://books.nl.go.kr/nill/contents/NI1030000000.do")
