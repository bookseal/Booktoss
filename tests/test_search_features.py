import unittest
from unittest.mock import patch
from urllib.parse import unquote_plus
from booktoss.search.multi_search import common_branches, loan_summary
from booktoss.catalogs.seoul_catalog import CatalogUpdate
from booktoss.search.search_jobs import SearchJobs
from booktoss.search import search_health

A = dict(lat=37, lon=127, name="a")
B = dict(lat=37, lon=127.001, name="b")
C = dict(lat=36, lon=127.001, name="c")


def book(branch, title, status="대출가능"):
    return dict(branch=branch, title=title, status=status)


class SearchFeatureTest(unittest.TestCase):
    def test_intersection_checks_title_radius_and_availability(self):
        sources = {"가": [book(x, "가") for x in [A, B, C]],
                   "나": [book(A, "나", "대출중"), book(B, "다"), book(C, "나")]}
        self.assertEqual(len(common_branches(sources, A, 5, False)), 1)
        self.assertFalse(common_branches(sources, A, 5, True))
        sources["나"].append(book(A, "나"))
        self.assertEqual(len(common_branches(sources, A, 5, True)), 1)

    def test_loan_summary_per_title(self):
        group = {"가": [book(A, "가", "대출중"), book(A, "가")], "나": [book(A, "나", "미확인")]}
        self.assertEqual(loan_summary(group), "1/2권 대출 가능 · 1권 미확인")
        group["나"].append(book(A, "나"))
        self.assertEqual(loan_summary(group), "2권 모두 대출 가능")
        group["다"] = [book(A, "다", "대출중")]
        self.assertEqual(loan_summary(group), "2/3권 대출 가능 · 1권 대출 불가")

    def test_multi_queue_atomic(self):
        manager = SearchJobs()
        self.addCleanup(manager.pool.shutdown)
        with patch.object(manager.pool, "submit"):
            pair = manager.get_many(["가", "나"], [])
            self.assertIsNone(manager.get_many(["다", "라"], []))
            self.assertEqual(len(manager.jobs), 2)
            self.assertIs(manager.get_or_start("가", [], "title"), pair[0])

    def test_aggregates_and_feedback_exclude_query(self):
        row = CatalogUpdate(dict(name="테스트관", region="테스트"), [], 0, "시간 초과 private-query")
        with patch.object(search_health, "_counts", search_health.defaultdict(search_health.Counter)):
            search_health.record(row, 1)
            search_health.record(CatalogUpdate(row.target, [], 0), 2)
            entry = search_health.snapshot()[0]
            self.assertEqual(entry["성공률(%)"], 50)
            self.assertEqual(entry["평균 응답(ms)"], 1500)
            self.assertEqual(entry["빈 결과"], 1)
            self.assertNotIn("private-query", str(entry) + unquote_plus(search_health.issue_url([row])))
