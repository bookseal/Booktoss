from datetime import datetime, timezone
import unittest

from booktoss.locations.visit_info import KST, _homepage, schedule, visit_html, visit_record


class VisitTest(unittest.TestCase):
    def setUp(self):
        self.record = dict(closed="매주 월요일+법정공휴일", weekday="09:00–18:00", saturday="10:00–15:00")

    def test_regular_schedule(self):
        def label(day, hour):
            return schedule(self.record, datetime(2026, 12, day, hour, tzinfo=KST))
        self.assertEqual(label(21, 12), "정기 휴관일")
        self.assertIn("개관 전", label(22, 8))
        self.assertIn("운영 시간대", label(22, 9))
        self.assertIn("운영 종료", label(22, 18))
        self.assertEqual(label(25, 12), "공휴일 휴관 예정")
        self.assertIn("10:00", label(26, 11))
        self.assertIn("확인 필요", label(27, 11))
        self.assertIn("정기 휴관일", schedule(self.record, datetime(2026, 12, 20, 17, tzinfo=timezone.utc)))

    def test_uncertain_dates(self):
        self.record["closed"] = "둘째 화요일+공휴일"
        self.assertIn("확인 필요", schedule(self.record, datetime(2026, 12, 8, 9, tzinfo=KST)))

    def test_branch_and_contact(self):
        branch = dict(name="기린도서관", lat=37.9552359, lon=128.3190141)
        self.assertIn("tel:033-462-2087", visit_html(branch))
        self.assertIn("lib.inje.go.kr", _homepage(branch))
        branch.update(lon=127, url="javascript:alert(1)", phone="<script>")
        self.assertIsNone(visit_record(branch))
        self.assertIsNone(_homepage(branch))
        self.assertEqual(visit_html(branch), "")

    def test_no_hours(self):
        self.assertEqual(visit_html(None), "")
        self.assertIn("tel:02-123-4567", visit_html({"phone": "02-123-4567"}))
