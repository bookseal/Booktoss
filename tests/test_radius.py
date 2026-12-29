"""Check staged catalog selection without making network requests."""

import unittest

from booktoss.search.search_jobs import SEARCH_RADII, targets_for_origin
from booktoss.locations.station_directory import STATIONS


def source_keys(targets):
    keys = []
    for target in targets:
        if "branch_codes" in target:
            keys.extend((target["portal"], code) for code in target["branch_codes"])
        elif "codes" in target:
            keys.extend((target["provider"], code) for code in target["codes"].split(","))
        else:
            keys.append(target["id"])
    return keys


class RadiusTest(unittest.TestCase):
    def test_each_source_is_requested_once(self):
        self.assertEqual(SEARCH_RADII, (5, 10, 15))
        for name in ("서면역", "일광역", "대전역", "수서역", "서울역", "남춘천역"):
            origin = next(row for row in STATIONS.values() if row["name"] == name)
            previous = ()
            for radius in SEARCH_RADII:
                with self.subTest(name=name, radius=radius):
                    extra = targets_for_origin(origin, radius, previous)
                    self.assertTrue(set(source_keys(previous)).isdisjoint(source_keys(extra)))
                    previous += extra
                    self.assertCountEqual(source_keys(previous), source_keys(targets_for_origin(origin, radius)))
