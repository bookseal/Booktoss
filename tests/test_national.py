"""Offline checks for railway coverage and national holding records."""

import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from booktoss.catalogs import daegu_catalog
from booktoss.catalogs import national_catalog as national
from booktoss.search.search_jobs import SearchJob, targets_for_origin
from booktoss.locations.station_directory import STATIONS, STATIONS_BY_REGION, build_origins


def html(source):
    return BeautifulSoup(source, "html.parser")


class NationalTest(unittest.TestCase):
    def test_origins_and_expansion(self):
        points, areas = build_origins(national.LIBRARIES)
        self.assertEqual(len(areas), 17)
        self.assertTrue(all(areas.values()))
        self.assertEqual(len(points), sum(map(len, areas.values())))
        self.assertEqual(len(STATIONS), 972)
        for area in ("대구", "울산", "광주", "경남", "경북"):
            self.assertTrue(STATIONS_BY_REGION[area])
        for name in ("동대구역", "광주송정역", "태화강역", "부평역", "구미역", "김해시청역", "한라도서관", "세종시립도서관"):
            origin = next(o for o in points.values() if o["name"] == name)
            targets = targets_for_origin(origin)
            self.assertIn(national.TARGET, targets, name)
            self.assertNotIn(national.TARGET, targets_for_origin(origin, 10, targets))
        self.assertNotIn(national.TARGET, targets_for_origin(next(o for o in STATIONS.values() if o["name"] == "수서역")))

    def test_union_search_and_preview(self):
        works = html("""<ul class="resultList expand"><li class="resultBookInfo"><p class="title">
            <a onclick="fnEdtionList('100')">바다 / 홍길동</a></p></li></ul>""")
        editions = html("""<ul class="searchList"><li><span class="bookName"><a>바다 / 홍길동</a></span>
            <a class="moreSearchList" onclick="fnLibList('200', this)">1개관</a></li></ul>""")
        holdings = html("""<ul class="searchList"><li><span class="bookName"><a onclick="fnPopupDetail('0', this)">한라도서관</a></span>
            <ul class="infoList"><li>지역 : 제주</li><li>청구기호 : 123</li></ul></li></ul>""")
        job = SearchJob("바다", (national.TARGET,))
        job.start_targets(job.targets)
        books = {}
        with patch.object(national, "read_page", side_effect=[works, editions, holdings]):
            national.lookup(job.query, "title", job.preview_national, books)
        preview = job.snapshot()[0][0]
        self.assertEqual(preview.books[0]["branch"]["area"], "제주")
        self.assertEqual(preview.books[0]["call_number"], "123")
        self.assertIn("미확인", preview.books[0]["status"])
        job.add(preview)
        self.assertEqual(len(job.snapshot()[0]), 1)
        self.assertFalse(job.snapshot()[-1])
        self.assertIsNone(national.resolve_branch("0", "경북", "한라도서관"))

    def test_daegu_status_and_code(self):
        soup = html("""<div class="search-info">총 1건</div><div class="row"><div class="bif">
              <a href="detail.do?manageCode=AD">[도서]바다</a><p>대출가능여부 : 대출불가</p>
              <p>청구기호 : 123</p></div></div>""")
        books, total = daegu_catalog.parse_response(soup, dict(daegu_catalog.TARGET, codes="AD"))
        self.assertEqual(total, 1)
        self.assertEqual(books[0]["status"], "대출불가")
        self.assertEqual(books[0]["branch"]["name"], "국채보상운동기념도서관")

    def test_empty_vs_unrecognized(self):
        self.assertEqual(national.parse_works(html('<p class="result_count"><span>0</span></p>')), [])
        with self.assertRaises(national.CatalogError):
            national.parse_works(html("<p>점검 중</p>"))
