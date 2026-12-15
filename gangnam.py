"""Search the public Gangnam library catalog and read its first results page."""

import re
from urllib.parse import quote, urlencode, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

SOURCE_URL = "https://library.gangnam.go.kr/intro/plusSearchDetail.do"
RESULT_URL = (
    "https://library.gangnam.go.kr/intro/menu/10004/program/30002/"
    "plusSearchResultList.do"
)
DETAIL_URL = RESULT_URL.replace("plusSearchResultList.do", "plusSearchResultDetail.do")
DETAIL_ACTION = re.compile(
    r"""fnSearchResultDetail\(\s*([0-9]+)\s*,\s*([0-9]+)\s*,\s*['"]([A-Z0-9]+)['"]\s*\)"""
)


class CatalogError(Exception):
    """The catalog could not provide a recognizable response."""


def cover_url(card):
    for image in card.select(".thumb img[src]"):
        url = urljoin(SOURCE_URL, image["src"])
        parts = urlsplit(url)
        # The portal also renders classification icons in this same container.
        if parts.scheme == "https" and parts.netloc == "search1.kakaocdn.net" and parts.path.startswith("/thumb/"):
            return quote(url, safe=":/%?&=+@,")
    return None


def parse_results(html):
    soup = BeautifulSoup(html, "html.parser")
    books = []
    for card in soup.select("ul.resultList > li"):
        title = card.select_one("dl.bookDataWrap dt.tit a")
        if title is None or not title.get_text(strip=True):
            continue
        fields = {}
        for field in card.select("dl.bookDataWrap dd > span"):
            for button in field.select("a"):
                button.decompose()
            label, separator, value = field.get_text(" ", strip=True).partition(":")
            if separator:
                fields[label.strip()] = value.strip()
        badge = card.select_one("div.bookStateBar p.txt b")
        status = badge.get_text(" ", strip=True) if badge else ""
        if not re.match(r"^대출\s*(가능|불가)(?:\s|\[|$)", status):
            status = "대출 상태 확인 불가"
        detail = DETAIL_ACTION.search(title.get("onclick", ""))
        detail_url = None
        if detail:
            rec_key, book_key, form_code = detail.groups()
            detail_url = DETAIL_URL + "?" + urlencode({
                "recKey": rec_key, "bookKey": book_key, "publishFormCode": form_code,
            })
        books.append({
            "title": title.get_text(" ", strip=True),
            "author": fields.get("저자"),
            "library": fields.get("도서관"),
            "call_number": fields.get("청구기호"),
            "status": status,
            "cover_url": cover_url(card),
            "detail_url": detail_url,
        })
    if not books and not (
        soup.select_one("#searchForm")
        and re.search(r"검색\s*결과[^\d가-힣]*0\s*건", soup.get_text(" ", strip=True))
    ):
        raise CatalogError("도서관 검색 결과의 형식을 확인할 수 없습니다.")
    return books


def search_books(title):
    try:
        response = requests.post(
            RESULT_URL,
            data={
                "searchType": "DETAIL",
                "searchCategory": "BOOK",
                "searchKey1": "TITLE",
                "searchKeyword1": title,
                "searchLibrary": "ALL",
                "searchRoom": "ALL",
                "searchSort": "SIMILAR",
                "searchOrder": "DESC",
                "searchRecordCount": "10",
                "currentPageNo": "1",
                "viewStatus": "IMAGE",
            },
            headers={"Referer": SOURCE_URL},
            timeout=(5, 15),
            allow_redirects=False,
        )
        if response.status_code != 200:
            raise CatalogError("도서관에서 검색 결과를 받지 못했습니다.")
    except requests.RequestException as error:
        raise CatalogError("도서관에 연결하지 못했습니다.") from error
    return parse_results(response.content)
