"""Search the public Gangnam library catalog."""

import re
from urllib.parse import quote, urlencode, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

SOURCE_URL = "https://library.gangnam.go.kr/intro/plusSearchDetail.do"
RESULT_URL = (
    "https://library.gangnam.go.kr/intro/menu/10004/program/30002/"
    "plusSearchResultList.do"
)
SIMPLE_URL = RESULT_URL.replace("/10004/program/30002/", "/10003/program/30001/")
PAGE_SIZE = 100
FIELD_KEYS = {"서명": "TITLE", "제목": "TITLE", "저자": "AUTHOR", "isbn": "ISBN"}
FIELD_MARKER = re.compile(r"(?<!\S)(서명|제목|저자|isbn)\s*:", re.IGNORECASE)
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
            "room": fields.get("자료실"),
            "call_number": fields.get("청구기호"),
            "status": status,
            "cover_url": cover_url(card),
            "detail_url": detail_url,
        })
    count = soup.select_one(".rtitle .themeFC")
    total_match = re.fullmatch(r"([0-9,]+)\s*건", count.get_text(strip=True)) if count else None
    total = int(total_match[1].replace(",", "")) if total_match else None
    if not books and total != 0:
        raise CatalogError("도서관 검색 결과의 형식을 확인할 수 없습니다.")
    return books, total


def search_fields(query):
    markers = list(FIELD_MARKER.finditer(query))
    if markers and markers[0].start() == 0:
        fields = []
        for index, marker in enumerate(markers):
            end = markers[index + 1].start() if index + 1 < len(markers) else len(query)
            value = query[marker.end():end].strip()
            key = FIELD_KEYS[marker[1].lower()]
            if not value or any(existing == key for existing, _ in fields):
                raise CatalogError("서명·저자·ISBN 뒤에 검색어를 한 번씩 입력해 주세요.")
            fields.append((key, value))
        return fields
    isbn = re.sub(r"[\s-]", "", query)
    if re.fullmatch(r"(?:[0-9]{13}|[0-9]{9}[0-9Xx])", isbn):
        return [("ISBN", isbn.upper())]
    return []


def search_books(query, page):
    fields = search_fields(query)
    data = {
        "searchLibrary": "ALL",
        "searchRoom": "ALL",
        "searchSort": "SIMILAR",
        "searchOrder": "DESC",
        "searchRecordCount": str(PAGE_SIZE),
        "currentPageNo": str(page),
        "viewStatus": "IMAGE",
    }
    if fields:
        data.update(searchType="DETAIL", searchCategory="BOOK")
        text_index = 1
        for key, value in fields:
            index = 5 if key == "ISBN" else text_index
            if key == "ISBN":
                value = re.sub(r"[\s-]", "", value).upper()
            else:
                text_index += 1
            data.update({
                f"searchKey{index}": key,
                f"searchKeyword{index}": value,
                f"searchOperator{index}": "AND",
            })
    else:
        data.update(searchType="SIMPLE", searchCategory="ALL", searchKey="ALL", searchKeyword=query)

    try:
        response = requests.post(
            RESULT_URL if fields else SIMPLE_URL, data=data,
            headers={"Referer": SOURCE_URL},
            timeout=(5, 15),
            allow_redirects=False,
        )
        if response.status_code != 200:
            raise CatalogError("도서관에서 검색 결과를 받지 못했습니다.")
    except requests.RequestException as error:
        raise CatalogError("도서관에 연결하지 못했습니다.") from error
    return parse_results(response.content)
