"""Offline checks for grouping, map layer data and status-aware ordering."""

import json
from unittest import TestCase
from unittest.mock import patch
from xml.etree.ElementTree import fromstring

from bs4 import BeautifulSoup

from booktoss.catalogs import daejeon_catalog
from booktoss.ui import results_view as results
from booktoss.catalogs import seoul_catalog


def sample(**changes):
    return dict({
        "branch": {"name": "나무도서관", "lat": 37.5, "lon": 127.03},
        "title": "바다", "author": "김별", "status": "대출중", "distance_km": 0.4, "year": "2015",
        "catalog_source": "city_direct", "detail_url": "https://example.org/book/1",
        "call_number": "123-김", "room": "일반", "region": "서울",
    }, **changes)


class ResultsTest(TestCase):
    def test_dedup_keeps_distinct_copies_and_prefers_local(self):
        local = sample()
        other = sample(status="대출 가능")
        volume = sample(call_number="123-김-v2")
        union = sample(catalog_source="kolisnet", status="소장 · 대출 상태 미확인")
        self.assertEqual(results.deduplicate([union, local, local, other, volume]), [local, other, volume])
        self.assertEqual(len(results.deduplicate([local, dict(union, year=2008)])), 2)
        self.assertEqual(len(results.deduplicate([local, dict(union, call_number="")])), 2)
        self.assertEqual(len(results.deduplicate([local, dict(local, registration="AB-12")])), 2)

    def test_sort_and_group(self):
        a = sample()
        b = sample(distance_km=0.8, year=None, status="대출 가능")
        c = sample(distance_km=1.2, year="2025년", branch=dict(a["branch"], lat=37.51))
        self.assertEqual(results.sorted_books([c, b, a], "거리순"), [a, b, c])
        self.assertEqual(results.sorted_books([a, b, c], "대출 가능순"), [b, a, c])
        self.assertEqual(results.sorted_books([b, c, a], "출판연도순"), [c, a, b])
        self.assertEqual(results.grouped([a, b, c]), [[a, b], [c]])
        self.assertEqual(results.summary([a, b]), "대출 가능 1건 · 대출 불가 1건")

    def test_directions_escape_and_map_layers(self):
        book = sample()
        links = results.map_links(dict(book["branch"], name='A/"&'))
        self.assertEqual(len(links), 2)
        self.assertTrue(all("A%2F%22%26" in link for link in links))
        with patch.object(results, "st") as st:
            results.render_map([book], book["branch"], 10)
        deck = json.loads(st.pydeck_chart.call_args.args[0].to_json())
        ring, dots = deck["layers"]
        self.assertEqual(ring["getRadius"], 10000)
        self.assertEqual(dots["radiusUnits"], "pixels")
        self.assertEqual(dots["data"][0]["point"], [127.03, 37.5])
        self.assertEqual(dots["data"][1]["label"], "나무도서관 · 0.4km")

    def test_view_limit_counts_units(self):
        books = [sample(), sample(status="대출가능")]
        for mode, expected in [("지도", 1), ("도서관별", 1), ("목록", 2)]:
            with patch.object(results, "st") as st:
                count = results.render_band_content(books, books[0]["branch"], 5, mode, "거리순",
                                                     lambda b, r: "<article></article>", 1)
                self.assertEqual(count, expected)
                self.assertEqual(st.html.call_args.args[0].count("<article>"), 1 if mode == "목록" else 2)

    def test_publication_year_sources(self):
        xml = fromstring("""<metaresult><resultinfo count="1" total="1">Success</resultinfo>
            <resultdata><record dbnum="1"><field name="TITLE"><content>바다</content></field>
            <field name="PubYear"><content>2019</content></field></record></resultdata></metaresult>""")
        books, _ = seoul_catalog.parse_records(xml, dict(id="1", kind="library", name="중앙", region="강북구"))
        self.assertEqual(results.publication_year(books[0]), 2019)
        soup = BeautifulSoup("""<div class="resultHeader"><div class="searchCnt">총 1건</div></div>
            <ul class="resultList"><li><dd class="title"><a href="/a">바다</a></dd>
            <dt>발행년</dt><dd>2025</dd><div class="holding"><span class="location"><a>중앙</a>
            </span></div></li></ul>""", "html.parser")
        books, _ = daejeon_catalog.parse_response(soup, daejeon_catalog.TARGET)
        self.assertEqual(results.publication_year(books[0]), 2025)
