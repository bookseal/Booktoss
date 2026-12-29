"""Region-specific catalog search adapters."""

from urllib.parse import quote, urlencode

from booktoss.legacy.gangnam import CatalogError, PAGE_SIZE, SOURCE_URL as GANGNAM_SOURCE_URL, search_books as search_gangnam
from booktoss.legacy.seocho import RESULT_PAGE_URL as SEOCHO_RESULT_URL, SOURCE_URL as SEOCHO_SOURCE_URL, search_books as search_seocho
from booktoss.legacy.songpa import RESULT_URL as SONGPA_RESULT_URL, SOURCE_URL as SONGPA_SOURCE_URL, search_books as search_songpa

REGIONS = ("강남구", "서초구", "송파구")
SOURCE_URLS = {
    "강남구": GANGNAM_SOURCE_URL,
    "서초구": SEOCHO_SOURCE_URL,
    "송파구": SONGPA_SOURCE_URL,
}
SEARCHERS = {
    "강남구": search_gangnam,
    "서초구": search_seocho,
    "송파구": search_songpa,
}


def source_url(region, query=""):
    if region == "서초구" and query:
        return SEOCHO_RESULT_URL + quote(query, safe="")
    if region == "송파구" and query:
        parameters = {
            "searchType": "SIMPLE",
            "searchCategory": "BOOK",
            "searchLibrary": "ALL",
            "searchKey": "ALL",
            "searchKeyword": query,
            "searchRecordCount": str(PAGE_SIZE),
            "currentPageNo": "1",
            "searchSort": "SIMILAR",
            "searchOrder": "DESC",
            "viewStatus": "IMAGE",
        }
        return SONGPA_RESULT_URL + "?" + urlencode(parameters)
    return SOURCE_URLS[region]


def search_books(region, query, page):
    try:
        searcher = SEARCHERS[region]
    except KeyError as error:
        raise CatalogError("지원하지 않는 도서관 지역입니다.") from error
    if region == "송파구":
        return searcher(query, page)
    books, total = searcher(query, page)
    return books, total, "direct"
