"""Official regional portals and branch-scoped public catalog searches."""
import json
import re
from urllib.parse import urlencode, urljoin, urlsplit

from bs4 import BeautifulSoup
import requests

from booktoss.paths import DATA_DIR
from booktoss.catalogs.gyeonggi_catalog import common_record
from booktoss.locations.library_directory import distance_km
from booktoss.catalogs.national_catalog import LIBRARIES, key
from booktoss.catalogs.seoul_catalog import CatalogError, CatalogUpdate

PORTALS = json.loads((DATA_DIR / "regional_portals.json").read_text(encoding="utf-8"))
DIRECT = {p["name"]: p for p in PORTALS if p.get("branches")}


def branch_index(portal):
    rows = {}
    for row in LIBRARIES:
        if row["area"] == portal["area"] and (not portal["district"] or row["district"] == portal["district"]):
            rows.setdefault(row["name"], row)
    return {code: rows[name] for code, name in portal["branches"].items()}


BRANCHES = {name: branch_index(portal) for name, portal in DIRECT.items()}


def nearby_portals(origin, radius):
    places = {(r["area"], r["district"]) for r in LIBRARIES
              if abs(r["lat"] - origin["lat"]) <= radius / 110 and distance_km(r, origin) <= radius}
    areas = {area for area, _ in places}
    return sorted((p for p in PORTALS if (p["area"], p["district"]) in places
                   or (not p["district"] and p["area"] in areas)),
                  key=lambda p: not p["district"])


def nearby_targets(origin, radius, previous, include_http):
    seen = {(t["portal"], code) for t in previous if "portal" in t for code in t["branch_codes"]}
    for name, portal in DIRECT.items():
        if not include_http and portal["url"].startswith("http:"):
            continue
        codes = tuple(code for code, row in BRANCHES[name].items()
                      if (name, code) not in seen and distance_km(row, origin) <= radius)
        if codes:
            region = f'{portal["area"]} {name}' if portal["district"] else name
            yield dict(id=f"regional:{name}:{','.join(codes)}", portal=name, branch_codes=codes,
                       region=region, name=region, provider="regional", url=portal["url"].split("?")[0])


def params(target, query, field):
    codes = target["branch_codes"]
    if target["portal"] == "김해시":
        return dict(manage_code=codes, stype="total" if field == "all" else field, sstring=query, _es=1)
    if target["portal"] == "강원교육청":
        return dict(manageCodes=codes, search="true", searchType="normal", searchKeyword=query,
                    searchCondition="searchTxt", searchInput=query, size=50)
    return dict(cmd_name="bookandnonbooksearch", search_type="detail", page_cnt=50,
                manage_code=",".join(codes), search_txt=query,
                search_item="search_author" if field == "author" else "search_title")


def search_url(target, query, field):
    return target["url"] + "?" + urlencode(params(target, query, field), doseq=True)


def text(node, selector):
    value = node.select_one(selector)
    return value.get_text(" ", strip=True) if value else ""


def parse(soup, target, query, field):
    name = target["portal"]
    branches = {key(row["name"]): row for code, row in BRANCHES[name].items() if code in target["branch_codes"]}
    if name == "세종시 도서관포털" and "MS" in target["branch_codes"]:
        branches["시립도서관"] = branches["세종시립도서관"]
    cards = soup.select({"김해시": ".wrap1 .text1", "강원교육청": ".book_item__contents"}.get(name, ".book_info"))
    if not cards:
        if re.search(r"검색 결과가 없습니다|검색결과 총 0 건|전체 0 개가 검색되었습니다", " ".join(soup.stripped_strings)):
            return []
        raise CatalogError("지역 도서관 검색 결과를 확인하지 못했습니다.")
    books = []
    for card in cards:
        if name == "김해시":
            link = card.select_one("a.h1")
            info = {text(li, ".t1").rstrip(" :"): text(li, ".t2") for li in card.select(".bu li")}
            library = info.get("도서관", "")
            status = text(card, ".button")
        else:
            link = card.select_one(".book_item__title a, .tit a")
            library = text(link, ".library, span") if link else ""
            info = {term.get_text(strip=True): text(term.parent, ".desc, dd")
                    for term in card.select(".term, dt")}
            status = text(card, ".book_status")
        if not link or not library:
            continue
        branch = branches.get(key(library))
        if not branch:
            continue
        title = link.get_text(" ", strip=True).removeprefix(library).strip()
        author = info.get("저자", "")
        detail = urljoin(target["url"], link.get("href", "").strip())
        if urlsplit(detail).netloc != urlsplit(target["url"]).netloc:
            detail = None
        book = common_record(target, title, author, branch["name"],
                             info.get("자료실") or info.get("소장위치") or info.get("자료위치"),
                             info.get("청구기호"), status, detail=detail)
        books.append(dict(book, branch=branch, year=info.get("발행년") or info.get("발행년도"),
                          registration=info.get("등록번호") or card.get("data-brn")))
    if not books:
        raise CatalogError("검색된 도서관의 지점을 확인하지 못했습니다.")
    if name == "강원교육청" and field != "all":
        books = [b for b in books if key(query) in key(b[field])]
    return books


def search(query, target, field):
    try:
        response = requests.get(target["url"], params=params(target, query, field), timeout=(6, 20 if target["portal"] == "인제군" else 13))
        response.raise_for_status()
        books = parse(BeautifulSoup(response.content, "html.parser"), target, query, field)
        return CatalogUpdate(target, books, len(books))
    except CatalogError as error:
        reason = str(error)
    except requests.exceptions.ConnectTimeout:
        reason = "운영 서버에서 도서관 연결 시간 초과"
    except requests.exceptions.ReadTimeout:
        reason = "도서관 응답 대기 시간 초과"
    except requests.exceptions.SSLError:
        reason = "도서관 보안 연결 실패"
    except requests.HTTPError as error:
        reason = f"도서관 서버 응답 HTTP {error.response.status_code}"
    except requests.RequestException:
        reason = "도서관 네트워크 연결 실패"
    return CatalogUpdate(target, [], 0, reason)


def portal_label(portal):
    label = portal["name"]
    if not label.startswith(portal["area"]):
        label = f'{portal["area"]} {label}'
    return label + (" (접속 미확인)" if portal.get("unverified") else "")
