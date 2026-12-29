import unittest

from bs4 import BeautifulSoup

from booktoss.catalogs import regional_catalog as regional
from booktoss.locations.station_directory import build_origins


class RegionalTests(unittest.TestCase):
    def test_village_origin_and_portals(self):
        points, _ = build_origins(regional.LIBRARIES)
        row = points["인제군 기린면 · 기린도서관 (도서관 기준)"]
        self.assertEqual({p["name"] for p in regional.nearby_portals(row, 5)}, {"인제군", "강원교육청"})
        self.assertEqual(len({p["area"] for p in regional.PORTALS}), 17)

    def test_branch_expansion(self):
        for branches in regional.BRANCHES.values():
            for row in branches.values():
                previous = []
                for radius in (5, 10, 15):
                    previous.extend(regional.nearby_targets(row, radius, previous, True))
                    keys = [(t["portal"], c) for t in previous for c in t["branch_codes"]]
                    self.assertEqual(len(keys), len(set(keys)))
                    self.assertEqual(set(keys), {(t["portal"], c)
                        for t in regional.nearby_targets(row, radius, (), True) for c in t["branch_codes"]})

    def test_gimhae_requires_opt_in(self):
        row = regional.BRANCHES["김해시"]["SH"]
        self.assertFalse(list(regional.nearby_targets(row, 5, (), False)))
        target = next(regional.nearby_targets(row, 5, (), True))
        soup = BeautifulSoup("""<div class="wrap1"><div class="text1">
            <span class="button">파손자료</span><a class="h1" href="view.do?book_key=1">바다</a>
            <ul class="bu"><li><span class="t1">도서관 :</span>
            <span class="t2">한림미래작은도서관</span></li></ul></div></div>""", "html.parser")
        result = regional.parse(soup, target, "바다", "all")
        self.assertEqual(result[0]["status"], "파손자료")
        self.assertEqual(result[0]["branch"], row)

    def test_inje_scope_and_empty(self):
        target = next(regional.nearby_targets(regional.BRANCHES["인제군"]["MB"], 5, (), False))
        self.assertEqual(regional.params(target, "한강", "author")["search_item"], "search_author")
        def parse(source):
            return regional.parse(BeautifulSoup(source, "html.parser"), target, "바다", "all")
        card = """<div class="book_info"><p class="tit"><a href="?reckey=1"><span>[기린도서관]</span>
            바다</a></p><p class="book_status">대출가능(비치)</p></div>"""
        result = parse(card + card.replace("기린", "원통"))
        self.assertEqual([(r["title"], r["library"]) for r in result], [("바다", "기린도서관")])
        self.assertEqual(parse("전체 0 개가 검색되었습니다."), [])
        with self.assertRaises(regional.CatalogError):
            parse("점검 중")

    def test_jeonui_excludes_jochiwon_until_15km(self):
        origin = regional.BRANCHES["세종시 도서관포털"]["MZ"]
        def codes(radius):
            return next(t["branch_codes"] for t in regional.nearby_targets(origin, radius, (), False)
                        if t["portal"] == "세종시 도서관포털")
        self.assertCountEqual(codes(5), ("MZ", "MK"))
        self.assertNotIn("MW", codes(10))
        self.assertIn("MW", codes(15))
