"""Search the Songpa integrated library catalog."""

import logging
import re
from time import time_ns
from urllib.parse import urlsplit
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup

from booktoss.legacy.gangnam import CatalogError, PAGE_SIZE

SOURCE_URL = "https://www.splib.or.kr/intro/menu/10003/program/30001/plusSearchSimple.do"
RESULT_URL = "https://www.splib.or.kr/intro/menu/10003/program/30001/plusSearchResultList.do"
LOGGER = logging.getLogger(__name__)
META_BASE_URL = "https://meta.seoul.go.kr/libseoul/index.php/"
META_SOURCE_URL = META_BASE_URL + "default_search"
META_SEARCH_URL = META_BASE_URL + "ajax/engine/deploy"
# Seoul Metropolitan Library lists this as "송파구 15개 도서관".
META_DB = "44381"
DIRECT_SOURCE = "songpa_direct"
META_SOURCE = "seoul_meta"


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


def search_direct(query, page):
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
        response = requests.get(
            RESULT_URL,
            params=data,
            headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
                "Referer": SOURCE_URL,
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            },
            timeout=(5, 20),
        )
        response.raise_for_status()
    except requests.RequestException as error:
        LOGGER.warning("Songpa direct GET failed: %s", type(error).__name__)
        raise CatalogError("송파구 통합도서관에 연결하지 못했습니다.") from error
    return parse_results(response.content)



def parse_meta_results(xml):
    try:
        root = ElementTree.fromstring(xml)
        info = root.find("resultinfo")
        if info is None or root.findtext("inputvariables/dbnum") != META_DB:
            raise ValueError("Unexpected search source")
        total = int(info.get("total", ""))
        count = int(info.get("count", ""))
        records = root.findall("./resultdata/record")
        if (info.text or "").strip() != "Success" or count != len(records) or total < count:
            raise ValueError("Unconfirmed search response")
    except (ElementTree.ParseError, ValueError, TypeError) as error:
        # The portal also reports a zero-result search as "Failed". It does not
        # distinguish that from a failed catalog lookup in this response.
        raise CatalogError("서울시 통합검색에서도 송파구 검색 결과를 확인하지 못했습니다.") from error

    books = []
    for record in records[:PAGE_SIZE]:
        if record.get("dbnum") != META_DB:
            raise CatalogError("서울시 통합검색의 도서관 정보를 확인할 수 없습니다.")
        fields = {field.get("name"): field for field in record.findall("field")}

        def content(name):
            field = fields.get(name)
            return (field.findtext("content") or "").strip() if field is not None else ""

        title = content("TITLE")
        library = content("도서관")
        if not title or not library:
            raise CatalogError("서울시 통합검색의 도서 정보를 확인할 수 없습니다.")
        detail = fields["TITLE"].findtext("url") or ""
        detail_parts = urlsplit(detail)
        if detail_parts.scheme != "https" or detail_parts.hostname not in {"www.splib.or.kr", "splib.or.kr"}:
            detail = None
        cover = content("Image")
        if not cover.startswith("https://"):
            cover = None
        books.append({
            "title": title,
            "author": content("Author"),
            "library": library,
            "room": content("Location"),
            "call_number": content("Call No"),
            "status": content("Loan") or "대출 상태 확인 불가",
            "cover_url": cover,
            "detail_url": detail,
        })
    return books, total


def search_meta(query, page):
    params = {
        "id": str(time_ns() // 10_000),
        "category1": "0",
        "category2": "0",
        "category3": "0",
        "text1": query,
        "text2": "",
        "text3": "",
        "op": "0",
        "op2": "0",
        "year1": "",
        "year2": "",
        "dbnum": META_DB,
        "display": PAGE_SIZE,
        "recstart": (page - 1) * PAGE_SIZE + 1,
        "sort": "rel",
    }
    try:
        response = requests.get(
            META_SEARCH_URL,
            params=params,
            headers={"X-Requested-With": "XMLHttpRequest", "Referer": META_SOURCE_URL},
            timeout=(5, 25),
        )
        response.raise_for_status()
    except requests.RequestException as error:
        LOGGER.warning("Songpa Seoul meta connection failed: %s", type(error).__name__)
        raise CatalogError("송파구 직접 검색과 서울시 통합검색 모두 연결하지 못했습니다.") from error
    return parse_meta_results(response.content)


def search_books(query, page):
    try:
        books, total = search_direct(query, page)
        return books, total, DIRECT_SOURCE
    except CatalogError as error:
        LOGGER.warning("Songpa direct search unavailable; using Seoul meta: %s", error)
    books, total = search_meta(query, page)
    return books, total, META_SOURCE
