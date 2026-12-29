"""Validation at the browser/server shelf boundary."""
import unittest

from booktoss.ui.personal import validate_action


class ShelfTests(unittest.TestCase):
    def action(self, **data):
        return validate_action(data, {"수서역": {}, "기린도서관": {}}, "수서역")

    def test_manual_location_wins_over_delayed_restore(self):
        action = {"kind": "restore", "from": "강남역", "label": "기린도서관"}
        self.assertIsNone(self.action(**action))
        action["from"] = "수서역"
        self.assertEqual(self.action(**action), {"kind": "origin", "label": "기린도서관"})
        self.assertIsNone(self.action(kind="origin", label="폐관"))

    def test_gps_has_only_valid_coordinates_and_time(self):
        self.assertIsNone(self.action(kind="gps", position={"lat": 123, "lon": 100}))
        raw = {"lat": 37, "lon": 127, "checked_at": "02/29 11:23:46", "accuracy": 21, "other": "x"}
        result = self.action(kind="gps", position=raw)["position"]
        self.assertEqual(result["accuracy"], 21)
        self.assertEqual(result["checked_at"], raw["checked_at"])
        self.assertNotIn("other", result)
        raw["checked_at"] = "[unsafe](xxx)"
        self.assertNotIn("checked_at", self.action(kind="gps", position=raw)["position"])

    def test_queries(self):
        self.assertEqual(self.action(kind="search", field="author", query=" 한강 ")["query"], "한강")
        for field, query in [("unknown", "한강"), ("title", ""), ("all", "a" * 161)]:
            self.assertIsNone(self.action(kind="search", field=field, query=query))
        for items in [[], ["a"], ["a", " a"], ["a", "b", "c", "d"], [1, 2], "aa"]:
            self.assertIsNone(self.action(kind="multi", queries=items))
        for items in [["a", "b"], ["a", "b", "c"]]:
            self.assertEqual(self.action(kind="multi", queries=items)["queries"], items)
