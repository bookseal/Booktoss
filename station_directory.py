"""Official urban and metropolitan rail station coordinates."""

import json
from pathlib import Path

DATA = json.loads(Path(__file__).with_name("station_directory.json").read_text(encoding="utf-8"))
STATIONS = {station["label"]: station for station in DATA["stations"]}
DEFAULT_STATION_LABEL = next(label for label, station in STATIONS.items() if station["name"] == "수서역")
