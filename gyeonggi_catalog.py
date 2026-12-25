"""Public catalog adapters for connected Gyeonggi cities."""

import re
import ssl
from pathlib import Path
from urllib.parse import urlencode, urljoin

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter

from seoul_catalog import CatalogError, CatalogUpdate, PAGE_SIZE, safe_url

TARGETS = (
    {"id": "namyangju", "provider": "city", "name": "남양주시도서관", "region": "남양주시", "url": "https://lib.nyj.go.kr/jyy/plusSearchResultList.do"},
    {"id": "guri", "provider": "city", "name": "구리시립도서관", "region": "구리시", "url": "https://www.gurilib.go.kr/inlib/menu/10018/program/30001/searchResultList.do"},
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
    total = count_from(node_text(soup, ".rtitle, .htitle.stitle"))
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
            path = {
                "seongnam": "/intro/menu/10041/program/30009/plusSearchResultDetail.do",
                "hanam": "/kolaseek/search/plusSearchDetailView.do",
                "namyangju": "/jyy/menu/10070/program/30017/plusSearchResultDetail.do",
            }[target["id"]]
            params = dict(zip(("recKey", "bookKey", "publishFormCode"), match.groups()))
            detail = urljoin(target["url"], path) + "?" + urlencode(params)
        books.append(common_record(target, title, fields.get("저자", ""), fields.get("도서관", fields.get("소장도서관", "")),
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


GURI_NAMES = {
    "인창": "인창도서관", "토평": "토평도서관", "교문방정환": "교문방정환도서관",
    "갈매": "갈매도서관", "인창작은도서관": "인창동작은도서관",
    "교문2동": "교문2동작은도서관", "수택1동": "수택1동작은도서관", "수택": "수택작은도서관",
}


def parse_guri(soup, target):
    total = count_from(node_text(soup, ".result_screen"))
    books = []
    for card in soup.select(".bookData"):
        title = node_text(card, ".book_name .kor")
        if not title:
            continue
        short_name = node_text(card, ".info03 span").strip("[]")
        library = GURI_NAMES.get(short_name, short_name)
        room = card.select_one(".info03 p")
        if room and room.select_one("span"):
            room.select_one("span").decompose()
        call = card.select_one(".info02 p")
        if call:
            for action in call.select("button, a"):
                action.decompose()
        title_node = card.select_one(".book_name")
        match = re.search(r"fnDetail\('([^']+)', '([^']+)', '([^']*)', '([^']+)'\)", title_node.get("onclick", ""))
        detail = None
        if match:
            params = dict(zip(("bookKey", "speciesKey", "isbn", "pubFormCode"), match.groups()))
            detail = urljoin(target["url"], "/inlib/menu/10018/program/30001/searchResultDetail.do") + "?" + urlencode(params)
        cover = card.parent.select_one(".bookImg img[src]")
        books.append(common_record(target, title, node_text(card, ".info01 .kor p"), library,
                                   room.get_text(" ", strip=True) if room else "",
                                   call.get_text(" ", strip=True) if call else "",
                                   node_text(card, ".bookBtnWrap .status"), cover.get("src") if cover else None, detail))
    return books, total


class NamyangjuTLSAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        # The municipal server sends an outdated intermediate. Supply its current
        # Sectigo issuer while retaining normal CA and hostname verification.
        context = ssl.create_default_context(cafile=requests.certs.where())
        context.load_verify_locations(cafile=str(Path(__file__).with_name("assets") / "sectigo-dv-r36.pem"))
        kwargs["ssl_context"] = context
        return super().init_poolmanager(*args, **kwargs)


def get_city_page(session, target, params):
    try:
        response = session.get(target["url"], params=params, timeout=(4, 10))
    except requests.exceptions.SSLError:
        raise
    except (requests.exceptions.ConnectionError, requests.exceptions.ReadTimeout):
        if target["id"] != "guri":
            raise
        # Both hostnames serve the city's same public catalog. Retry a failed
        # connection once using the other official hostname.
        alternate_url = target["url"].replace("www.gurilib.go.kr", "gurilib.go.kr", 1)
        response = session.get(alternate_url, params=params, timeout=(4, 10))
    response.raise_for_status()
    return BeautifulSoup(response.content, "html.parser")


def city_params(query, target, search_field="all"):
    params = {"searchType": "SIMPLE", "searchKeyword": query, "searchRecordCount": PAGE_SIZE, "currentPageNo": 1}
    search_key = {"all": "ALL", "title": "TITLE", "author": "AUTHOR"}[search_field]
    if target["id"] == "seongnam":
        params.update(searchCategory="BOOK", searchKey=search_key, searchPbLibrary="ALL")
    elif target["id"] == "hanam":
        params.update(searchCategory="ALL", searchKey=search_key)
    elif target["id"] == "namyangju":
        params.update(searchCategory="ALL", searchKey=search_key, searchLibrary="ALL")
    else:
        params.update(searchManageCode="ALL", searchDisplay=80)
        if search_field != "all":
            params.update(searchType="ADVANCED", searchKeyword="")
            field = {"title": "searchAdvTitle", "author": "searchAdvAuthor"}[search_field]
            params[field] = query
    return params


def guri_search_link(query, search_field):
    from urllib.parse import urlencode
    target = next(item for item in TARGETS if item["id"] == "guri")
    return target["url"] + "?" + urlencode(city_params(query, target, search_field))


def search_city(query, target, search_field="all"):
    params = city_params(query, target, search_field)
    try:
        with requests.Session() as session:
            session.headers.update({"User-Agent": "Mozilla/5.0", "Referer": target["url"]})
            if target["id"] == "namyangju":
                session.mount("https://lib.nyj.go.kr/", NamyangjuTLSAdapter())
            parser = {"gwacheon": parse_gwacheon, "guri": parse_guri}.get(target["id"], parse_jnet)
            books, total = parser(get_city_page(session, target, params), target)
            if target["id"] in ("guri", "gwacheon") and total > 80 and len(books) == 80:
                params["currentPageNo"] = 2
                more, _ = parser(get_city_page(session, target, params), target)
                books.extend(more)
            books = books[:PAGE_SIZE]
        if total and not books:
            raise CatalogError("도서관 검색 결과의 형식을 확인하지 못했습니다.")
        return CatalogUpdate(target, books, total)
    except requests.exceptions.SSLError:
        return CatalogUpdate(target, [], 0, "도서관 HTTPS 인증서 검증 실패")
    except requests.exceptions.ConnectTimeout:
        return CatalogUpdate(target, [], 0, "도서관 서버 접속 시간 초과")
    except requests.exceptions.ReadTimeout:
        return CatalogUpdate(target, [], 0, "도서관 응답 대기 시간 초과")
    except requests.exceptions.Timeout:
        return CatalogUpdate(target, [], 0, "도서관 연결 또는 응답 시간 초과")
    except requests.exceptions.HTTPError as error:
        return CatalogUpdate(target, [], 0, f"도서관 HTTP 응답 오류 ({error.response.status_code})")
    except requests.exceptions.ConnectionError:
        return CatalogUpdate(target, [], 0, "도서관 서버 연결 실패")
    except (requests.RequestException, CatalogError, ValueError) as error:
        return CatalogUpdate(target, [], 0, str(error) if isinstance(error, CatalogError) else "도서관 연결 또는 응답 확인 실패")
