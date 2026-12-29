"""Public physical-book search for Gyeonggi education libraries."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from booktoss.catalogs.gyeonggi_catalog import common_record, count_from, node_text
from booktoss.catalogs.seoul_catalog import CatalogError, CatalogUpdate, PAGE_SIZE

SOURCE_URL = "https://lib.goe.go.kr/lib/intro/search/index.do"
TARGETS = (
    {"id": "education-MH", "provider": "education", "code": "MH", "region": "성남시", "name": "경기도교육청성남도서관"},
    {"id": "education-MG", "provider": "education", "code": "MG", "region": "과천시", "name": "경기도교육청과천도서관"},
)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": SOURCE_URL + "?menu_idx=10",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
}
EMPTY_FIELDS = (
    "separateShelfCode", "facet_manage_code", "facet_author", "facet_publisher",
    "facet_pub_year", "facet_subject_code", "facet_media_code", "reSearchTitle",
    "reSearchAuthor", "reSearchPubler", "reSearchKeyword", "search_text", "search_type",
    "book_list", "author", "publer", "keyword", "search_start_date", "search_end_date", "subjectCode",
)
FIELD_PATTERN = re.compile(r"(저자|출판사|발행년도|자료유형|청구기호|도서관|자료실|부록)\s*:\s*")


def parse_response(soup, target):
    text = soup.get_text(" ", strip=True)
    match = re.search(r"검색결과\s+총\s*([\d,]+)\s*건", text)
    if match is None:
        if "찾으시는 자료가 없습니다." in text and not soup.select_one("a.book-title"):
            return CatalogUpdate(target, [], 0)
        raise CatalogError("교육청 검색 결과 건수를 확인하지 못했습니다.")
    total = count_from(match.group())
    books = []
    for card in soup.select("div.item:has(a.book-title)"):
        title_node = card.select_one("a.book-title")
        title = node_text(title_node, "span") or title_node.get_text(" ", strip=True)
        fields = FIELD_PATTERN.split(node_text(card, ".book-status-info"))
        values = {name: value.strip(" |") for name, value in zip(fields[1::2], fields[2::2])}
        if values.get("도서관") != target["name"]:
            raise CatalogError("교육청 검색 대상과 응답 도서관이 일치하지 않습니다.")
        status = node_text(card, ".stateArea .state")
        cover = card.select_one("img[src]")
        book = common_record(
            target, title, values.get("저자", ""), target["name"], values.get("자료실", ""),
            values.get("청구기호", ""), status, urljoin(SOURCE_URL, cover["src"]) if cover else None,
            urljoin(SOURCE_URL, title_node["href"]), year=values.get("발행년도", ""),
        )
        book["catalog_source"] = "education"
        books.append(book)
    if len(books) != min(total, PAGE_SIZE):
        raise CatalogError("교육청 검색 결과의 형식을 확인하지 못했습니다.")
    return CatalogUpdate(target, books, total)


def search_education(query, target, search_field="all"):
    params = {key: "" for key in EMPTY_FIELDS}
    params.update(menu_idx=10, viewPage=1, booktype="BOOK", libraryCodes=target["code"],
                  _libraryCodes="on", sortField="NONE", sortType="ASC", rowCount=PAGE_SIZE)
    # The education portal's basic search is a title search; author is a separate native field.
    params["author" if search_field == "author" else "title"] = query
    try:
        with requests.Session() as session:
            session.headers.update(HEADERS)
            session.get(SOURCE_URL, params={"menu_idx": 10}, timeout=(4, 8)).raise_for_status()
            response = session.get(SOURCE_URL, params=params, timeout=(4, 12))
            response.raise_for_status()
        return parse_response(BeautifulSoup(response.content, "html.parser"), target)
    except (requests.RequestException, CatalogError, ValueError) as error:
        return CatalogUpdate(target, [], 0, str(error) if isinstance(error, CatalogError) else "교육청 도서관 연결 또는 응답 확인 실패")
