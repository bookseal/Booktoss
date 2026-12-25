"""Resolve library names against public location snapshots without guessing distances."""

from collections import defaultdict
import json
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
import re

DATA = json.loads(Path(__file__).with_name("seoul_library_directory.json").read_text(encoding="utf-8"))
BUSAN_LIBRARIES = json.loads(Path(__file__).with_name("busan_libraries.json").read_text(encoding="utf-8"))
DATA["libraries"].extend(BUSAN_LIBRARIES)
STATION = DATA["station"]
NEARBY_RADIUS_KM = 5
ALIASES = {
    ("마포구", "마포평생아현분관"): "마포평생학습관아현분관",
    ("중랑구", "중랑"): "중랑구립정보도서관",
    ("중랑구", "중랑숲"): "중랑숲어린이도서관",
    ("대전광역시", "아가랑도서관"): "아가랑도서관(분관)",
    ("대전광역시", "유성엑스포도서관"): "유성엑스포도서관(분관)",

    ("성남시", "경기성남교육도서관"): "경기도교육청성남도서관",
    ("하남시", "하남미사도서관"): "하남시미사도서관",
    ("강남구", "논현문화마루(별관)"): "논현문화마루도서관(별관)",
    ("강남구", "대치1작은도서관"): "대치1동작은도서관",
    ("서초구", "청소년"): "서초청소년도서관",
    ("서초구", "방배숲"): "서초방배숲환경도서관",
    ("서초구", "그림책"): "서초그림책도서관",
    ("서초구", "서이"): "서이도서관",
    ("서초구", "반포"): "반포도서관",
    ("서초구", "내곡"): "내곡도서관",
    ("서초구", "양재"): "양재도서관",
    ("서초구", "우면"): "우면도서관",
    ("서초구", "잠원"): "잠원도서관",
    ("서초구", "방배"): "방배도서관",
}


def normalize(name, region=""):
    name = re.sub(r"\s+", "", name or "").strip("[]")
    for prefix in ("서울특별시교육청", "서울시교육청", "서울특별시", region + "립" if region else "", region):
        if prefix and name.startswith(prefix):
            name = name[len(prefix):]
    return name


def name_keys(name, region=""):
    key = normalize(name, region)
    keys = {key}
    for suffix in ("작은도서관", "주민도서관", "어린이도서관", "도서관", "문고"):
        if key.endswith(suffix) and len(key) > len(suffix) + 1:
            keys.add(key[:-len(suffix)])
    return keys - {""}


EXACT = defaultdict(list)
SHORT = defaultdict(list)
MAP = defaultdict(list)
for row in DATA["libraries"]:
    region, name = row["region"], row["name"]
    if region:
        EXACT[(region, normalize(name, region))].append(row)
        for key in name_keys(name, region):
            SHORT[(region, key)].append(row)
    else:
        MAP[normalize(name)].append(row)


def unambiguous(rows):
    if not rows:
        return None
    first = rows[0]
    if any(abs(row["lat"] - first["lat"]) > .0015 or abs(row["lon"] - first["lon"]) > .0015 for row in rows):
        return None
    return first


def find_library(region, name):
    if not name or "," in name:
        return None
    name = ALIASES.get((region, name), name)
    key = normalize(name, region)
    exact = EXACT.get((region, key), [])
    # Prefer the dated national registry over previous approximate coordinates.
    standard = [row for row in exact if row["source"] == "standard"]
    location = unambiguous(standard or exact)
    if location:
        return location
    matches = []
    for variant in name_keys(name, region):
        matches.extend(SHORT.get((region, variant), []))
    location = unambiguous(matches)
    if location:
        return location
    # The city map is indexed by exact names only; do not infer a district
    # from ambiguous names. The result source already determines the district.
    return unambiguous(MAP.get(normalize(name), []))


def distance_km(location, origin=STATION):
    if location is None:
        return None
    lat1, lon1 = radians(origin["lat"]), radians(origin["lon"])
    lat2, lon2 = radians(location["lat"]), radians(location["lon"])
    value = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371.0088 * 2 * asin(sqrt(min(1, value)))


def nearby_regions(origin, regions, radius=NEARBY_RADIUS_KM):
    """Find supported regions with a known library within the nearby radius."""
    nearest = {}
    for library in DATA["libraries"]:
        region = library["region"]
        if region in regions:
            distance = distance_km(library, origin)
            if distance <= radius:
                nearest[region] = min(distance, nearest.get(region, float("inf")))
    return tuple(sorted(nearest, key=nearest.get))
