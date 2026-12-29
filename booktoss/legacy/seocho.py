"""Search the Seocho integrated library catalog API."""

from functools import lru_cache

import requests
from bs4 import BeautifulSoup

from booktoss.legacy.gangnam import CatalogError, PAGE_SIZE

SOURCE_URL = "https://public.seocholib.or.kr"
SEARCH_URL = SOURCE_URL + "/api/search/seocho"
LIBRARY_INFO_URL = SOURCE_URL + "/api/common/libraryInfo"
RESULT_PAGE_URL = SOURCE_URL + "/KeywordSearchResult/"


@lru_cache(maxsize=1)
def library_codes():
    try:
        response = requests.get(LIBRARY_INFO_URL, timeout=(5, 15))
        response.raise_for_status()
        payload = response.json()
        libraries = payload["contents"]["libList"]
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        raise CatalogError("서초구 도서관 목록을 가져오지 못했습니다.") from error

    codes = [
        item["manageCode"]
        for item in libraries
        if item.get("manageCode") and item["manageCode"] != "ALL"
    ]
    if not codes:
        raise CatalogError("서초구 도서관 목록 형식을 확인할 수 없습니다.")
    return codes, {item["manageCode"]: item["libName"] for item in libraries if item.get("manageCode")}


def parse_results(payload, library_names):
    try:
        contents = payload["contents"]
        records = contents["bookList"]
        total = int(contents.get("totalCount", contents.get("allTotalCount", 0)))
    except (KeyError, TypeError, ValueError) as error:
        raise CatalogError("서초구 통합도서관 검색 결과의 형식을 확인할 수 없습니다.") from error

    books = []
    for record in records:
        title = BeautifulSoup(record.get("title", ""), "html.parser").get_text(" ", strip=True)
        if not title:
            continue
        cover = record.get("coverUrl") or None
        if cover and not cover.startswith("https://"):
            cover = None
        books.append({
            "title": title,
            "author": record.get("author") or "",
            "library": library_names.get(record.get("manageCode"), record.get("libName", "")),
            "room": record.get("shelfLocName") or "",
            "call_number": record.get("callNo") or "",
            "status": record.get("loanStatus") or "대출 상태 확인 불가",
            "cover_url": cover,
            "detail_url": None,
        })

    if not books and total != 0:
        raise CatalogError("서초구 통합도서관 검색 결과의 형식을 확인할 수 없습니다.")
    return books, total


def search_books(query, page):
    codes, library_names = library_codes()
    payload = {
        "searchKeyword": query,
        "pubFormCode": "ALL",
        "page": str(page),
        "display": str(PAGE_SIZE),
        "article": "SCORE",
        "order": "DESC",
        "manageCode": codes,
    }
    try:
        response = requests.post(
            SEARCH_URL,
            json=payload,
            headers={"Referer": SOURCE_URL + "/"},
            timeout=(5, 20),
        )
        response.raise_for_status()
        result = response.json()
    except (requests.RequestException, ValueError) as error:
        raise CatalogError("서초구 통합도서관에 연결하지 못했습니다.") from error
    if result.get("result", {}).get("code") != "Y":
        raise CatalogError("서초구 통합도서관에서 검색 결과를 받지 못했습니다.")
    return parse_results(result, library_names)
