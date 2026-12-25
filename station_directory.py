"""Official urban and metropolitan rail station coordinates."""

import json
from pathlib import Path

DATA = json.loads(Path(__file__).with_name("station_directory.json").read_text(encoding="utf-8"))
DATA["stations"].extend(json.loads(Path(__file__).with_name("busan_stations.json").read_text(encoding="utf-8")))
STATIONS = {station["label"]: station for station in DATA["stations"]}
DEFAULT_STATION_LABEL = next(label for label, station in STATIONS.items() if station["name"] == "수서역")

REGION_PREFIXES = {
    "서울특별시": "서울",
    "서울시": "서울",
    "경기도": "경기",
    "인천광역시": "인천",
    "인천시": "인천",
    "충청남도": "충청",
    "충남": "충청",
    "대전광역시": "충청",
    "부산광역시": "부산",
    "강원도": "강원",
}
STATION_REGIONS = {
    label: REGION_PREFIXES[station["address"].split()[0]]
    for label, station in STATIONS.items()
}
STATIONS_BY_REGION = {region: [] for region in ("서울", "경기", "충청", "인천", "강원", "부산")}
for label, region in STATION_REGIONS.items():
    STATIONS_BY_REGION[region].append(label)
DEFAULT_STATION_REGION = STATION_REGIONS[DEFAULT_STATION_LABEL]
