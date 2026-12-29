"""Busan public library portal. Restrict the first page to nearby branches."""

from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from booktoss.catalogs.gyeonggi_catalog import common_record, count_from, node_text, year_from
from booktoss.locations.library_directory import BUSAN_LIBRARIES, NEARBY_RADIUS_KM, distance_km
from booktoss.catalogs.seoul_catalog import CatalogError, CatalogUpdate, PAGE_SIZE

TARGET = {
    "id": "busan", "provider": "city", "name": "부산광역시 도서관포털",
    "region": "부산광역시", "url": "https://library.busan.go.kr/portal/intro/search/indexForAllDetail.do",
}
BY_CODE = {row["code"]: row for row in BUSAN_LIBRARIES}


def nearby_target(origin, radius=NEARBY_RADIUS_KM, excluded=()):
    codes = ",".join(code for code, row in BY_CODE.items() if code not in excluded and distance_km(row, origin) <= radius)
    # SearchJobs keys the shared cache by target ID.
    return dict(TARGET, id="busan:" + codes, codes=codes)


def parse_response(soup, target):
    if soup.find("b", string=lambda text: text and text.strip() == "찾으시는 자료가 없습니다."):
        return [], 0
    total = count_from(node_text(soup, "#search_result .search-info"))
    books = []
    for card in soup.select("#search_result .row"):
        link = card.select_one("a.name[href]")
        if not link:
            continue
        code = parse_qs(urlsplit(link["href"]).query).get("manageCode", [""])[0]
        if code not in target["codes"].split(","):
            continue
        fields = {}
        for label in card.select(".book-status-info > span"):
            if label.next_sibling:
                fields[label.get_text(strip=True)] = str(label.next_sibling).strip(" :\r\n\t")
        cover = card.select_one(".thumb img[src]")
        books.append(common_record(
            target, link.get_text("", strip=True), fields.get("저자", ""), BY_CODE[code]["name"],
            fields.get("자료실", ""), fields.get("청구기호", ""), node_text(card, ".stateArea .state"),
            cover["src"] if cover else None, urljoin(target["url"], link["href"]), year=year_from(fields),
        ))
    if total and not books:
        raise CatalogError("부산 도서관 검색 결과의 형식을 확인하지 못했습니다.")
    return books[:PAGE_SIZE], total


def search_city(query, target, search_field="all"):
    params = dict(menu_idx=12, booktype="BOOKANDNONBOOK", mode="tBookList", page_id="result",
                  viewPage=1, rowCount=PAGE_SIZE, libraryCodes=target["codes"])
    params["author" if search_field == "author" else "title"] = query
    try:
        response = requests.get(target["url"], params=params, timeout=(4, 12))
        response.raise_for_status()
        books, total = parse_response(BeautifulSoup(response.content, "html.parser"), target)
        return CatalogUpdate(target, books, total)
    except CatalogError as error:
        return CatalogUpdate(target, [], 0, str(error))
    except (requests.RequestException, ValueError):
        return CatalogUpdate(target, [], 0, "부산 도서관 연결 또는 응답 확인 실패")
