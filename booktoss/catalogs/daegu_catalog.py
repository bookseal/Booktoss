"""Daegu municipal portal, scoped to the additional nearby branch codes."""

from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup
from curl_cffi import requests

from booktoss.catalogs.gyeonggi_catalog import common_record, count_from, node_text, year_from
from booktoss.catalogs.national_catalog import LIBRARIES
from booktoss.catalogs.seoul_catalog import CatalogError, CatalogUpdate

TARGET = {"id": "daegu", "provider": "daegu", "name": "대구광역시 통합도서관",
          "region": "대구광역시", "url": "https://library.daegu.go.kr/dgulib/intro/search/indexAll.do"}
BY_CODE = {r["dg"]: r for r in LIBRARIES if r.get("dg")}


def parse_response(soup, target):
    if soup.find(string=lambda text: text and text.strip() == "찾으시는 자료가 없습니다."):
        return [], 0
    total = count_from(node_text(soup, ".search-info"))
    books = []
    for card in soup.select(".row .bif"):
        title = card.select_one("a[href*='manageCode=']")
        if not title:
            continue
        code = parse_qs(urlsplit(title["href"]).query).get("manageCode", [""])[0]
        if code not in BY_CODE or code not in target["codes"].split(","):
            continue
        branch = BY_CODE[code]
        fields = {}
        for p in card.select("p"):
            label, _, value = p.get_text(" ", strip=True).partition(":")
            fields[label.strip()] = value.strip()
        image = card.find_parent(class_="row").select_one(".thumb img[src]")
        record = common_record(target, title.get_text("", strip=True).removeprefix("[도서]").strip(),
                               fields.get("저자", ""), branch["name"], fields.get("소장도서관", "").partition("/")[2].split(":")[-1].strip(),
                               fields.get("청구기호", ""), fields.get("대출가능여부", ""),
                               urljoin(target["url"], image["src"]) if image else None,
                               urljoin(target["url"], title["href"]), year=year_from(fields))
        books.append(dict(record, branch=branch))
    if total and not books:
        raise CatalogError("대구 도서관 검색 결과를 확인하지 못했습니다.")
    return books, total


def search_city(query, target, search_field):
    params = dict(menu_idx=7, booktype="BOOKANDNONBOOK", libraryCodes=target["codes"], rowCount=20)
    params["author" if search_field == "author" else "title"] = query
    try:
        response = requests.get(target["url"], params=params, timeout=28)
        response.raise_for_status()
        books, total = parse_response(BeautifulSoup(response.content.decode("utf-8"), "html.parser"), target)
        return CatalogUpdate(target, books, total)
    except (requests.RequestsError, CatalogError, ValueError) as exc:
        return CatalogUpdate(target, [], 0, str(exc) if isinstance(exc, CatalogError) else f"대구 통합도서관 연결 실패 ({type(exc).__name__})")
