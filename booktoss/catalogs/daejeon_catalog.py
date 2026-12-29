"""Public Daejeon integrated library search."""

from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from booktoss.catalogs.gyeonggi_catalog import common_record, count_from, node_text, year_from
from booktoss.catalogs.seoul_catalog import CatalogError, CatalogUpdate, PAGE_SIZE

TARGET = {
    "id": "daejeon", "provider": "city", "name": "대전공공도서관",
    "region": "대전광역시", "url": "https://www.u-library.kr/search/tot/result",
}


def parse_response(soup, target):
    total = count_from(node_text(soup, ".resultHeader .searchCnt"))
    books = []
    for card in soup.select("ul.resultList > li"):
        title_node = card.select_one("dd.title a[href]")
        if not title_node:
            continue
        fields = {label.get_text(" ", strip=True): label.find_next_sibling("dd") for label in card.select("dt")}
        author = fields["저자"].get_text(" ", strip=True) if fields.get("저자") else ""
        call_number = fields["청구기호"].get_text(" ", strip=True) if fields.get("청구기호") else ""
        cover = card.select_one("dd.book img[src]")
        year = year_from({k: v.get_text(" ", strip=True) for k, v in fields.items() if v})
        for holding in card.select(".holding .location a"):
            status = holding.select_one(".availableBtn")
            status_text = status.get_text(" ", strip=True) if status else ""
            if status:
                status.decompose()
            library = holding.get_text(" ", strip=True)
            if not library:
                continue
            books.append(common_record(target, title_node.get_text(" ", strip=True), author,
                                       library, "", call_number, status_text,
                                       cover.get("src") if cover else None,
                                       urljoin(target["url"], title_node["href"]), year=year))
    return books[:PAGE_SIZE], total


def search_city(query, target, search_field="all"):
    try:
        response = requests.get(target["url"], params={"st": "KWRD", "si": {"all": "TOTAL", "title": "1", "author": "2"}[search_field], "q": query, "cpp": PAGE_SIZE},
                                headers={"User-Agent": "Mozilla/5.0"}, timeout=(4, 12))
        response.raise_for_status()
        books, total = parse_response(BeautifulSoup(response.content, "html.parser"), target)
        if total and not books:
            raise CatalogError("대전 도서관 검색 결과의 형식을 확인하지 못했습니다.")
        return CatalogUpdate(target, books, total)
    except (requests.RequestException, CatalogError, ValueError) as error:
        return CatalogUpdate(target, [], 0, str(error) if isinstance(error, CatalogError) else "대전 도서관 연결 또는 응답 확인 실패")
