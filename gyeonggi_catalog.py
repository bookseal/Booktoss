"""Public catalog adapters for three Gyeonggi cities near Suseo."""

import re
from urllib.parse import urlencode, urljoin

import requests
from bs4 import BeautifulSoup

from seoul_catalog import CatalogError, CatalogUpdate, PAGE_SIZE, safe_url

TARGETS = (
    {"id": "seongnam", "provider": "city", "name": "성남시립도서관", "region": "성남시", "url": "https://www.snlib.go.kr/intro/plusSearchResultList.do"},
    {"id": "hanam", "provider": "city", "name": "하남시립도서관", "region": "하남시", "url": "https://www.hanamlib.go.kr/kolaseek/search/plusSearchResultList.do"},
    {"id": "gwacheon", "provider": "city", "name": "과천시도서관", "region": "과천시", "url": "https://www.gclib.go.kr/lib/program/searchResultList.do"},
)


def node_text(node, selector):
    child = node.select_one(selector)
    return child.get_text(" ", strip=True) if child else ""


def count_from(text):
    match = re.search(r"총\s*([\d,]+)\s*건", text)
    if not match:
        raise CatalogError("검색 결과 건수를 확인하지 못했습니다.")
    return int(match.group(1).replace(",", ""))


def common_record(target, title, author, library, room, call_number, status, cover=None, detail=None):
    return {
        "title": title, "author": author, "library": library, "room": room,
        "call_number": call_number, "status": status or "대출 상태 확인 불가",
        "cover_url": safe_url(cover) if cover and cover.startswith("https:") else None,
        "detail_url": safe_url(detail), "region": target["region"],
        "target_name": target["name"], "catalog_source": "city_direct",
    }


def parse_jnet(soup, target):
    sn = target["id"] == "seongnam"
    total = count_from(node_text(soup, ".rtitle" if sn else ".htitle.stitle"))
    books = []
    for card in soup.select("ul.resultList > li"):
        title_node = card.select_one("dl.bookDataWrap dt.tit a")
        if not title_node:
            continue
        title = title_node.get_text(" ", strip=True)
        if not sn:
            title = re.sub(r"^\d+\.\s*", "", title)
        fields = {}
        for field in card.select("dl.bookDataWrap dd > span"):
            for action in field.select("a, button"):
                action.decompose()
            name, sep, value = field.get_text(" ", strip=True).partition(":")
            if sep:
                fields[name.strip()] = value.strip()
        cover = card.select_one(".thumb .img img[src]")
        detail = None
        match = re.search(r"fnSearch(?:ResultDetail|DetailView)\((\d+),\s*(\d+),\s*'([^']+)'\)", title_node.get("onclick", ""))
        if match:
            path = "/intro/menu/10041/program/30009/plusSearchResultDetail.do" if sn else "/kolaseek/search/plusSearchDetailView.do"
            params = dict(zip(("recKey", "bookKey", "publishFormCode"), match.groups()))
            detail = urljoin(target["url"], path) + "?" + urlencode(params)
        books.append(common_record(target, title, fields.get("저자", ""), fields.get("도서관", ""),
                                   fields.get("자료실", ""), fields.get("청구기호", ""),
                                   node_text(card, ".bookStateBar .txt b"), cover.get("src") if cover else None, detail))
    return books[:PAGE_SIZE], total


GWACHEON_NAMES = {"정보과학": "정보과학도서관", "문원": "문원도서관", "중앙동주민센터": "중앙동주민센터 작은도서관"}


def parse_gwacheon(soup, target):
    total = count_from(node_text(soup, ".result_screen"))
    books = []
    for card in soup.select(".bookData"):
        title = node_text(card, ".book_name .kor")
        if not title:
            continue
        room = node_text(card, ".info03 p")
        short_name = node_text(card, ".info03 span").strip("[]")
        library = GWACHEON_NAMES.get(short_name, short_name)
        call = card.select(".info02 p")
        if len(call) > 1:
            for button in call[1].select("button, a"):
                button.decompose()
        cover = card.parent.select_one(".bookImg img[src], .thumb img[src]")
        books.append(common_record(target, title, node_text(card, ".info01 .kor p"), library,
                                   room, call[1].get_text(" ", strip=True) if len(call) > 1 else "",
                                   node_text(card, ".bookBtnWrap .status"), cover.get("src") if cover else None))
    return books[:PAGE_SIZE], total


def search_city(query, target):
    params = {"searchType": "SIMPLE", "searchKeyword": query, "searchRecordCount": PAGE_SIZE, "currentPageNo": 1}
    if target["id"] == "seongnam":
        params.update(searchCategory="BOOK", searchKey="ALL", searchPbLibrary="ALL")
    elif target["id"] == "hanam":
        params.update(searchCategory="ALL", searchKey="ALL")
    else:
        params.update(searchManageCode="ALL")
    try:
        response = requests.get(target["url"], params=params, headers={"User-Agent": "Mozilla/5.0", "Referer": target["url"]}, timeout=(4, 10))
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")
        parser = parse_gwacheon if target["id"] == "gwacheon" else parse_jnet
        books, total = parser(soup, target)
        if total and not books:
            raise CatalogError("도서관 검색 결과의 형식을 확인하지 못했습니다.")
        return CatalogUpdate(target, books, total)
    except (requests.RequestException, CatalogError, ValueError) as error:
        return CatalogUpdate(target, [], 0, str(error) if isinstance(error, CatalogError) else "도서관 연결 또는 응답 확인 실패")
