import unittest

from booktoss.ui.search_bar import validate_bar


class SearchBarTests(unittest.TestCase):
    def test_valid_search(self):
        self.assertEqual(validate_bar(dict(kind="search", query=" 한강 ", field="author")),
                         dict(kind="search", query="한강", field="author"))
        request = dict(kind="multi", queries=["소년이 온다", "채식주의자"], radius=15)
        self.assertEqual(validate_bar(request), request)

    def test_invalid_payloads(self):
        for action in [None, "home", {"kind": "gps"}, dict(kind="search", field="x", query="a"),
                       dict(kind="multi", queries=["a", "a"], radius=5),
                       dict(kind="multi", queries=["a", "b"], radius=25)]:
            self.assertEqual(validate_bar(action), {})
