"""Find a common branch across two or three separate title searches."""
from collections import defaultdict
import re

import streamlit as st

from booktoss.locations.library_directory import distance_km
from booktoss.ui.results_view import branch_key, deduplicate, loan_class
from booktoss.search.search_jobs import targets_for_origin
from booktoss.search.search_health import issue_url


def normalize(value):
    return re.sub(r"[\W_]+", "", value.casefold())


def common_branches(results, origin, radius, available_only):
    by_branch = defaultdict(dict)
    for title, books in results.items():
        for book in deduplicate(books):
            distance = distance_km(book.get("branch"), origin)
            if distance is None or distance > radius or normalize(title) not in normalize(book["title"]):
                continue
            if available_only and loan_class(book["status"]) != "available":
                continue
            by_branch[branch_key(book)].setdefault(title, []).append(dict(book, distance_km=distance))
    groups = [group for group in by_branch.values() if len(group) == len(results)]
    return sorted(groups, key=lambda group: next(iter(group.values()))[0]["distance_km"])


def loan_summary(group):
    statuses = [{loan_class(copy["status"]) for copy in copies} for copies in group.values()]
    available = sum("available" in row for row in statuses)
    if available == len(group):
        return f"{available}권 모두 대출 가능"
    unknown = sum("available" not in row and "unknown" in row for row in statuses)
    missing = len(group) - available - unknown
    parts = [f"{available}/{len(group)}권 대출 가능"]
    if missing:
        parts.append(f"{missing}권 대출 불가")
    if unknown:
        parts.append(f"{unknown}권 미확인")
    return " · ".join(parts)


def start(manager, titles, origin, radius, http):
    titles = tuple(t.strip() for t in titles if t.strip())
    if (len(titles) not in (2, 3) or any(len(t) > 160 for t in titles)
            or len({normalize(t) for t in titles if normalize(t)}) != len(titles)):
        st.warning("서로 다른 책 제목을 각각 160자 이내로 두세 개 입력해 주세요.")
        return False
    targets = targets_for_origin(origin, radius, include_http=http)
    if not targets:
        st.info("선택한 반경에서 조회할 도서관이 없습니다. 반경을 넓혀 보세요.")
        return False
    jobs = manager.get_many(titles, targets)
    if not jobs:
        st.warning("앞선 검색을 처리하고 있습니다. 잠시 후 다시 시도해 주세요.")
        return False
    st.session_state["multi_jobs"] = (jobs, radius)
    st.session_state.pop("radius_jobs", None)
    st.session_state.pop("active_query", None)
    st.session_state["search_started"] = True
    return True


def render(jobs, origin, radius, book_card):
    running = any(job.snapshot()[3] is None for job in jobs)

    @st.fragment(run_every=2 if running else None)
    def compare():
        st.subheader(f"함께 소장한 도서관 · {radius}km 이내")
        st.caption("검색원에 부담을 주지 않도록 한 권씩 조회합니다. 제목에 입력한 글자가 포함된 자료를 비교하므로 저자와 판본도 확인하세요.")
        results, errors, finished, details = {}, [], True, []
        for job in jobs:
            updates, started, _, end, *_ = job.snapshot()
            results[job.query] = [b for u in updates for b in u.books]
            errors.extend(u for u in updates if u.error)
            finished &= end is not None
            status = "완료" if end else "검색 중" if started else "대기"
            details.append(f"{job.query} · {status} · {len(results[job.query]):,}건 수신")
        if running and finished:
            st.rerun()
        done = sum(job.snapshot()[3] is not None for job in jobs)
        with st.expander(f"{'검색 종료' if finished else '검색 중'} · {done}/{len(jobs)}권 · 책별 진행 상황"):
            for detail in details:
                st.text(detail)
        if errors:
            st.warning("일부 검색원에서 응답을 받지 못했습니다. 확인한 소장처만 비교합니다.")
            st.link_button("오류 제보하기", issue_url(errors))
        only = st.checkbox("모든 책을 대출할 수 있는 곳만 보기", key="multi_available")
        groups = common_branches(results, origin, radius, only)
        if only and not groups and finished and common_branches(results, origin, radius, False):
            st.info("함께 소장한 도서관은 있지만 모든 책의 대출 가능 여부가 확인된 곳은 없어요. 필터를 해제해 보세요.")
        elif not groups and finished and errors:
            st.info("응답한 도서관 중에서는 조건에 맞는 곳을 찾지 못했어요. 응답하지 않은 곳에 책이 있을 수 있으니 잠시 후 다시 검색해 주세요.")
        elif not groups and finished:
            st.info("조건을 충족하는 도서관을 확인하지 못했어요. 반경을 넓히거나 더 짧은 제목으로 검색해 보세요.")
        if groups:
            st.write(f"공통 소장관 {len(groups)}곳")
        for group in groups:
            first = next(iter(group.values()))[0]
            with st.expander(f'{first["branch"]["name"]} · {first["distance_km"]:.1f}km · {loan_summary(group)}'):
                for title, copies in group.items():
                    copies.sort(key=lambda b: loan_class(b["status"]) != "available")
                    st.text(f"{title} · {len(copies)}건 중 대표 자료")
                    st.html('<section class="bt-results">' + book_card(copies[0], copies[0]["region"]) + '</section>')
    compare()
