"""Present geocoded catalog rows without confusing records with physical copies."""

from collections import Counter, defaultdict
from html import escape
from math import asinh, log2, radians, tan
import re
from urllib.parse import quote

import pydeck as pdk
import streamlit as st


def loan_class(status):
    compact = "".join((status or "").split())
    if compact.startswith(("대출가능", "관외대출가능")):
        return "available"
    if compact.startswith(("대출불가", "대출중", "관외대출중", "관외대출불가", "방문대출불가", "책가방대출중", "파손자료")):
        return "unavailable"
    return "unknown"


def publication_year(book):
    stamp = str(book.get("year") or "")
    match = re.search(r"(?<!\d)(1\d{3}|20\d{2})(?!\d)", stamp)
    return int(match[1]) if match else 0


def _normal(value):
    return "".join((value or "").split()).casefold()


def branch_key(book):
    branch = book.get("branch") or {}
    name = _normal(branch.get("name") or book.get("library"))
    if "lat" in branch and "lon" in branch:
        return name, round(branch["lat"], 5), round(branch["lon"], 5)
    return name, book.get("region"), branch.get("address")


def deduplicate(books):
    """Prefer local holdings over matching union summaries, retaining distinct copies."""
    result = []
    direct = defaultdict(list)
    union = []
    seen = set()
    for book in books:
        branch = branch_key(book)
        call = _normal(book.get("call_number"))
        identity = (branch, _normal(book.get("title")), call)
        detail = book.get("detail_url")
        source = book.get("catalog_source")
        if detail or book.get("registration"):
            fingerprint = (identity, source, detail, book.get("registration"),
                           book.get("room"), book.get("status"), publication_year(book))
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
        if source == "kolisnet":
            union.append((identity, book))
        else:
            if call:
                direct[identity].append(book)
            result.append(book)
    for identity, book in union:
        # Without a shared call number, title alone cannot establish an edition.
        year = publication_year(book)
        if not any(not year or not publication_year(local) or year == publication_year(local)
                   for local in direct.get(identity, ())):
            result.append(book)
    return result


def map_links(branch):
    """Only destination data is embedded. The map service can ask for the start."""
    if not branch or "lat" not in branch or "lon" not in branch:
        return []
    lat, lon = float(branch["lat"]), float(branch["lon"])
    name = quote(branch["name"], safe="")
    # Naver's desktop directions URL uses Web Mercator meters.
    x, y = 6378137 * radians(lon), 6378137 * asinh(tan(radians(lat)))
    naver = f"https://map.naver.com/p/directions/-/{x:.3f},{y:.3f},{name},,PLACE_POI/-/transit"
    kakao = f"https://map.kakao.com/link/map/{name},{lat},{lon}"
    return [f'<a href="{url}" target="_blank" rel="noopener noreferrer">{label}</a>'
            for url, label in ((naver, "네이버 길찾기"), (kakao, "카카오맵"))]


def sorted_books(books, sort):
    def order(book):
        rank = 0
        if sort == "대출 가능순":
            rank = {"available": 0, "unavailable": 1, "unknown": 2}[loan_class(book["status"])]
        elif sort == "출판연도순":
            rank = -publication_year(book)
        return rank, book["distance_km"], book["title"].casefold()
    return sorted(books, key=order)


def grouped(books):
    by_branch = defaultdict(list)
    for book in books:
        by_branch[branch_key(book)].append(book)
    return list(by_branch.values())


def summary(group):
    counts = Counter(loan_class(book["status"]) for book in group)
    return " · ".join(f"{label} {counts[key]}건" for key, label in (
        ("available", "대출 가능"), ("unavailable", "대출 불가"), ("unknown", "미확인")
    ) if counts[key])


def map_points(books):
    points = []
    for group in grouped(books):
        first = group[0]
        branch = first["branch"]
        states = {loan_class(b["status"]) for b in group}
        color = ([21, 132, 75] if "available" in states else
                 [106, 114, 128] if "unknown" in states else [197, 55, 52])
        points.append({"point": [branch["lon"], branch["lat"]], "color": color,
                       "label": f'{branch["name"]} · {first["distance_km"]:.1f}km',
                       "summary": summary(group)})
    return points


def render_map(books, origin, radius):
    center = [origin["lon"], origin["lat"]]
    ring = pdk.Layer("ScatterplotLayer", id="radius", data=[{"point": center}], get_position="point",
                     get_radius=radius * 1000, stroked=True, line_width_min_pixels=2,
                     get_line_color=[36, 96, 184, 180], get_fill_color=[36, 96, 184, 15])
    points = map_points(books)
    # Keep a larger blue ring visible if the selected origin is itself a branch.
    points.insert(0, {"point": center, "color": [28, 92, 191], "label": "기준 위치",
                      "summary": f"직선 {radius}km", "size": 13})
    for point in points[1:]:
        point["size"] = 8
    dots = pdk.Layer("ScatterplotLayer", id="branches", data=points, get_position="point", pickable=True,
                     get_fill_color="color", get_radius="size", radius_units="'pixels'",
                     stroked=True, get_line_color=[255, 255, 255], line_width_min_pixels=1.5)
    view = pdk.ViewState(longitude=center[0], latitude=center[1], zoom=11 - log2(radius / 5))
    st.caption(f"🔵 기준 위치 · 반경 {radius}km　🟢 대출 가능　🔴 대출 불가　⚪ 상태 미확인")
    st.pydeck_chart(pdk.Deck(layers=[ring, dots], initial_view_state=view, map_style="light",
                             tooltip={"text": "{label}\n{summary}"}), height=420)


def render_band_content(shown, origin, radius, mode, sort, book_card, limit):
    ordered = sorted_books(shown, sort)
    if mode == "지도":
        render_map(ordered, origin, radius)

    def cards(books):
        return '<section class="bt-results">' + "".join(book_card(b, b["region"]) for b in books) + "</section>"

    if mode == "목록":
        st.html(cards(ordered[:limit]))
        return len(ordered)
    groups = grouped(ordered)
    st.caption(f"도서관 {len(groups):,}곳 · 상태별 건수는 검색 기록 기준입니다.")
    rows = []
    for group in groups[:limit]:
        first = group[0]
        name = escape(first["branch"]["name"])
        rows.append(
            '<details style="border:1px solid #d7e2d8;border-radius:12px;padding:.85rem;margin:.45rem 0">'
            '<summary style="cursor:pointer;color:#224e39;line-height:1.75">'
            f'<strong>{name}</strong> · {first["distance_km"]:.1f}km · {summary(group)}</summary>'
            f'{cards(group)}</details>'
        )
    st.html("".join(rows))
    return len(groups)
