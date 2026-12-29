"""Geocoded public holdings from the National Library of Korea's KOLIS-NET."""

from collections import OrderedDict, defaultdict
import json
import re
from time import monotonic, sleep
from urllib.parse import urlencode

import requests
from bs4 import BeautifulSoup

from booktoss.paths import DATA_DIR
from booktoss.catalogs.gyeonggi_catalog import common_record
from booktoss.locations.library_directory import distance_km
from booktoss.catalogs.seoul_catalog import CatalogError, CatalogUpdate

BASE = "https://www.nl.go.kr/kolisnet/search/"
TARGET = {"id": "kolisnet", "provider": "national", "region": "국가자료종합목록",
          "name": "국립중앙도서관 국가자료종합목록", "url": BASE + "searchResultList.do"}
LIBRARIES = json.loads((DATA_DIR / "national_libraries.json").read_text(encoding="utf-8"))
DIRECT_CITIES = {"성남시", "하남시", "남양주시", "구리시", "과천시"}
MAX_WORKS = 3
MAX_EDITIONS = 6


def key(text):
    return re.sub("[^가-힣a-z0-9]", "", text.lower())


def group(area):
    return "광주" if area in ("광주", "전남") else area


def uses_union(row):
    return row["area"] not in ("서울", "부산", "대전") and not (
        row["area"] == "경기" and row["district"] in DIRECT_CITIES)


BY_ID = {}
BY_NAME = defaultdict(list)
BRANCHES = []
for row in LIBRARIES:
    if not uses_union(row):
        continue
    BRANCHES.append(row)
    if row.get("rec"):
        BY_ID[row["rec"]] = row
    for name in {key(row["name"]), *row.get("aliases", [])}:
        BY_NAME[group(row["area"]), name].append(row)


def resolve_branch(code, area, name):
    if code in BY_ID:
        return BY_ID[code]
    prefix = {"전남광주통합특별시": "광주", "충청남도": "충남", "충청북도": "충북",
              "경상남도": "경남", "경상북도": "경북", "전라북도": "전북", "전라남도": "전남"}
    province = group(prefix.get(area, area[:2]))
    full = key(name)
    short = re.sub(r"^(?:대구|인천|울산|광주|세종)(?:광역시|특별자치시)(?:교육청|립)?", "", full)
    for variant in dict.fromkeys((full, short)):
        rows = BY_NAME.get((province, variant), [])
        if rows:
            if all(distance_km(r, rows[0]) < 0.15 for r in rows):
                return rows[0]
            return None


def search_params(query, field):
    return {"tab": "BKGM", "keywordType1": "total" if field == "all" else field, "keyword1": query}


def search_url(query, field):
    return TARGET["url"] + "?" + urlencode(search_params(query, field))


def number(text):
    m = re.search(r"[\d,]+", text)
    return int(m[0].replace(",", "")) if m else 0


def parse_works(soup):
    works = []
    for item in soup.select("ul.resultList.expand .resultBookInfo"):
        link = item.select_one(".title a[onclick]")
        match = link and re.search(r"fnEdtionList\('(\d+)'", link["onclick"])
        if match:
            title, _, author = link.get_text("", strip=True).partition("/")
            works.append((match[1], title.strip(), author.strip()))
    if not works:
        count = soup.select_one(".result_count span")
        if not count or count.get_text(strip=True) != "0":
            raise CatalogError("국가자료종합목록 검색 결과를 확인하지 못했습니다.")
    return works[:MAX_WORKS]


def parse_editions(soup):
    editions = []
    for row in soup.select("ul.searchList > li"):
        lib = row.select_one(".moreSearchList[onclick]")
        title = row.select_one(".bookName a")
        match = lib and re.search(r"fnLibList\('(\d+)'", lib["onclick"])
        if match and title and number(lib.get_text()):
            text = " ".join(title.stripped_strings)
            editions.append((number(lib.get_text()), match[1], " ".join(text.split())))
    return sorted(editions, key=lambda entry: -entry[0])


def parse_holdings(soup, bib, title, author):
    for row in soup.select("ul.searchList > li"):
        link = row.select_one(".bookName a[onclick]")
        match = link and re.search(r"fnPopupDetail\('(\d+)'", link["onclick"])
        if not match:
            continue
        fields = {}
        for li in row.select(".infoList li"):
            label, _, value = li.get_text(" ", strip=True).partition(":")
            fields[label.strip()] = value.strip()
        branch = resolve_branch(match[1], fields.get("지역", ""), link.get_text(strip=True))
        if not branch:
            continue
        detail = BASE + "searchResultDetail.do?publishFormCode=BO&bibKey=" + bib
        record = common_record(TARGET, title, author, branch["name"], "", fields.get("청구기호", ""),
                               "소장 · 대출 상태 미확인", detail=detail)
        yield dict(record, branch=branch, catalog_source="kolisnet", year=fields.get("발행년"))


def read_page(session, path, params):
    try:
        response = session.get(BASE + path, params=params, timeout=(5, 12))
    except (requests.ConnectionError, requests.Timeout):
        sleep(0.5)
        response = session.get(BASE + path, params=params, timeout=(5, 12))
    response.raise_for_status()
    return BeautifulSoup(response.content.decode("utf-8"), "html.parser")


def nearby_branches(origin, radius):
    for row in BRANCHES:
        if abs(row["lat"] - origin["lat"]) <= radius / 110 and abs(row["lon"] - origin["lon"]) <= radius / 85:
            yield row


def lookup(query, field, preview, books):
    # No geographic information is sent to the national catalog.
    started = monotonic()
    with requests.Session() as session:
        works = parse_works(read_page(session, "searchResultList.do", search_params(query, field)))
        editions = []
        for work, title, author in works:
            if monotonic() - started > 40:
                break
            page = read_page(session, "searchResultEditonList.do",
                             {"tab": "BKGM", "ufKey": work, "bibPageSize": 100})
            choices = parse_editions(page)
            if not choices:
                continue
            editions.extend((rank, bib, desc, work, title, author)
                            for rank, (_, bib, desc) in enumerate(choices))
            # Fetch the most widely held edition first so results appear early.
            if len(editions) == len(choices):
                read_edition(session, editions[0], books)
                if preview and books:
                    preview(list(books.values()))
        if works and not editions:
            raise CatalogError("국가자료종합목록에서 소장관 목록을 확인하지 못했습니다.")
        for item in sorted(editions[1:], key=lambda x: x[0])[:MAX_EDITIONS - 1]:
            if monotonic() - started > 40:
                raise CatalogError("일부 판본의 조회 시간이 초과됐습니다.")
            read_edition(session, item, books)
            if preview and books:
                preview(list(books.values()))


def read_edition(session, item, books):
    _, bib, description, work, title, author = item
    page = read_page(session, "include/searchResultHoldingLib.do", {"bibKey": bib})
    if not page.select_one("ul.searchList li"):
        raise CatalogError("국가자료종합목록 소장관 응답을 확인하지 못했습니다.")
    edition, _, by = description.partition(" / ")
    for book in parse_holdings(page, bib, edition or title, by or author):
        branch = book["branch"]
        books.setdefault((work, branch["area"], branch["address"], branch["name"]), book)


# SearchJobs serializes jobs. Share a bounded catalog cache across origins.
_cache = OrderedDict()


def search(query, field, preview=None):
    cache_key = (query, field)
    entry = _cache.get(cache_key)
    if entry and monotonic() - entry[0] < 300:
        return CatalogUpdate(TARGET, entry[1], len(entry[1]))
    books = {}
    try:
        lookup(query, field, preview, books)
    except (requests.RequestException, UnicodeError, CatalogError) as exc:
        message = str(exc) if isinstance(exc, CatalogError) else f"국가자료종합목록 연결 실패 ({type(exc).__name__})"
        return CatalogUpdate(TARGET, list(books.values()), len(books), message)
    records = list(books.values())
    _cache[cache_key] = monotonic(), records
    if len(_cache) > 12:
        _cache.popitem(last=False)
    return CatalogUpdate(TARGET, records, len(records))
