"""Official urban and metropolitan rail station coordinates."""

import json
import re
from pathlib import Path

DATA = json.loads(Path(__file__).with_name("station_directory.json").read_text(encoding="utf-8"))
DATA["stations"].extend(json.loads(Path(__file__).with_name("busan_stations.json").read_text(encoding="utf-8")))
DATA["stations"].extend(json.loads(Path(__file__).with_name("additional_stations.json").read_text(encoding="utf-8")))
STATIONS = {station["label"]: station for station in DATA["stations"]}
DEFAULT_STATION_LABEL = next(label for label, station in STATIONS.items() if station["name"] == "수서역")

REGION_PREFIXES = {
    "서울특별시": "서울",
    "서울시": "서울",
    "경기도": "경기",
    "인천광역시": "인천",
    "인천시": "인천",
    "충청남도": "충남",
    "충남": "충남",
    "대전광역시": "대전",
    "부산광역시": "부산",
    "강원도": "강원",
}
STATION_REGIONS = {
    label: station.get("area") or REGION_PREFIXES[station["address"].split()[0]]
    for label, station in STATIONS.items()
}
STATIONS_BY_REGION = {region: [] for region in ("서울", "경기", "인천", "부산", "대구", "대전", "광주", "울산", "세종", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주")}
for label, region in STATION_REGIONS.items():
    STATIONS_BY_REGION[region].append(label)
DEFAULT_STATION_REGION = STATION_REGIONS[DEFAULT_STATION_LABEL]


def build_origins(libraries):
    points = STATIONS.copy()
    by_area = {area: sorted(labels) for area, labels in STATIONS_BY_REGION.items()}
    for branch in libraries:
        area = branch["area"]
        town = re.search(r"(?:^|\s)([가-힣]{1,8}[읍면])(?=\s)", branch["address"])
        district = branch["district"] + (" " + town[1] if town else "")
        label = f'{district} · {branch["name"]} (도서관 기준)'
        if label in points:
            label = f'{branch["name"]} ({branch["address"]})'
        if label not in points:
            points[label] = branch
            by_area[area].append(label)
    return points, by_area
