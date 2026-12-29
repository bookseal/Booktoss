import unittest
from unittest.mock import patch

import requests

from booktoss.catalogs import regional_catalog
from booktoss.locations.origin_filter import group_options, initial
from booktoss.locations.station_directory import build_origins


class OriginFilterTest(unittest.TestCase):
    def test_every_origin_appears_once_by_name(self):
        origins, areas = build_origins(regional_catalog.LIBRARIES)
        for area, labels in areas.items():
            groups = group_options(labels, origins)
            with self.subTest(area=area):
                self.assertCountEqual(labels, [label for group in groups.values() for label in group])
                self.assertNotIn("전체", groups)
        self.assertIn("인제군 기린면 · 기린도서관 (도서관 기준)",
                      group_options(areas["강원"], origins)["ㄱ"])

    def test_initial(self):
        for name, expected in [("수서역", "ㅅ"), ("까치산역", "ㄱ"), ("쌍문역", "ㅅ"),
                               ("4.19민주묘지역", "기타"), ("LH다독", "기타"), ("힣", "ㅎ")]:
            self.assertEqual(initial(name), expected)

    def test_network_errors_are_distinct_and_do_not_leak_query(self):
        target = next(regional_catalog.nearby_targets(
            regional_catalog.BRANCHES["김해시"]["SH"], 5, (), True))
        errors = set()
        for kind in (requests.ConnectTimeout, requests.ReadTimeout, requests.exceptions.SSLError,
                     requests.ConnectionError):
            with patch.object(regional_catalog.requests, "get", side_effect=kind("private-query")):
                update = regional_catalog.search("private-query", target, "title")
                self.assertFalse(update.books)
                self.assertNotIn("private-query", update.error)
                errors.add(update.error)
        self.assertEqual(len(errors), 4)
