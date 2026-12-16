"""Search the Songpa integrated library catalog."""

import logging
import re

import requests
from bs4 import BeautifulSoup

from gangnam import CatalogError, PAGE_SIZE

SOURCE_URL = "https://www.splib.or.kr/intro/menu/10003/program/30001/plusSearchSimple.do"
RESULT_URL = "https://www.splib.or.kr/intro/menu/10003/program/30001/plusSearchResultList.do"
LOGGER = logging.getLogger(__name__)


def parse_results(html):
    soup = BeautifulSoup(html, "html.parser")
    books = []

    for card in soup.select(".bookArea"):
        title_node = card.select_one(".bookData .title")
        title = title_node.get_text(" ", strip=True) if title_node else ""
        if not title:
            continue

        author_node = card.select_one(".book_info.info01")
        metadata = card.select(".book_info.info02 span")
        locations = card.select(".book_info.info03 span")
        status_node = card.select_one(".bookBtnWrap .status")
        cover_node = card.select_one(".bookImg img[src]")

        status = status_node.get_text(" ", strip=True) if status_node else "대출 상태 확인 불가"
        cover = cover_node.get("src") if cover_node else None
        if cover and "noimg" in cover.lower():
            cover = None

        books.append({
            "title": title,
            "author": author_node.get_text(" ", strip=True) if author_node else "",
            "library": locations[0].get_text(" ", strip=True) if locations else "",
            "room": locations[1].get_text(" ", strip=True) if len(locations) > 1 else "",
            "call_number": metadata[-1].get_text(" ", strip=True) if len(metadata) > 2 else "",
            "status": status,
            "cover_url": cover,
            "detail_url": None,
        })

    text = soup.get_text(" ", strip=True)
    count_match = re.search(r"검색결과\s*총\s*([0-9,]+)\s*건", text)
    total = int(count_match[1].replace(",", "")) if count_match else None
    if not books and total != 0:
        raise CatalogError("송파구 통합도서관 검색 결과의 형식을 확인할 수 없습니다.")
    return books, total


def search_books(query, page):
    data = {
        "searchType": "SIMPLE",
        "searchCategory": "BOOK",
        "searchLibrary": "ALL",
        "searchKey": "ALL",
        "searchKeyword": query,
        "searchRecordCount": str(PAGE_SIZE),
        "currentPageNo": str(page),
        "searchSort": "SIMILAR",
        "searchOrder": "DESC",
        "viewStatus": "IMAGE",
    }
    try:
        response = requests.post(
            RESULT_URL,
            data=data,
            headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
                "Referer": SOURCE_URL,
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            },
            timeout=(10, 30),
        )
        response.raise_for_status()
    except requests.RequestException as error:
        LOGGER.warning("Songpa catalog request failed: %s", error)
        raise CatalogError("송파구 통합도서관에 연결하지 못했습니다.") from error
    return parse_results(response.content)
