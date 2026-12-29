"""Build visit_data.json from the 전국도서관표준데이터 JSON row array.

Source: https://www.data.go.kr/data/15013109/standard.do
Run from repository root:
uv run --with holidays==0.111 python tools/build_visit_data.py path/to/rows.json
"""
from datetime import date
import json
from pathlib import Path
import re
import sys

import holidays


def interval(start, end):
    if not all(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", s or "") for s in (start, end)):
        return ""
    return f"{start}–{end}" if start < end else ""


def build(rows):
    # Keep the newest snapshot at a given point, retaining the branch name.
    entries = {}
    for row in sorted(rows, key=lambda r: r["REFERENCE_DATE"]):
        if not row.get("LATITUDE") or not row.get("LONGITUDE"):
            continue
        lat, lon = float(row["LATITUDE"]), float(row["LONGITUDE"])
        name = row["LBRRY_NM"].strip()
        phone = row.get("PHONE_NUMBER", "")
        if not re.fullmatch(r"0[1-9]\d{0,2}-[1-9]\d{2,3}-\d{4}", phone):
            phone = ""
        entries[name, lat, lon] = {
            "name": name, "lat": lat, "lon": lon,
            "weekday": interval(row["WEEKDAY_OPER_OPEN_HHMM"], row["WEEKDAY_OPER_COLSE_HHMM"]),
            "saturday": interval(row["SAT_OPER_OPER_OPEN_HHMM"], row["SAT_OPER_CLOSE_HHMM"]),
            "holiday": interval(row["HOLIDAY_OPER_OPEN_HHMM"], row["HOLIDAY_CLOSE_OPEN_HHMM"]),
            "closed": row["CLOSE_DAY"], "phone": phone, "url": row.get("HOMEPAGE_URL", "").strip(),
            "as_of": date.fromisoformat(row["REFERENCE_DATE"]).isoformat(),
        }
    return sorted(entries.values(), key=lambda e: (e["name"], e["lat"], e["lon"]))


if __name__ == "__main__":
    entries = build(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")))
    years = list(range(2026, 2031))
    calendar = {"years": years, "holidays": sorted(d.isoformat() for d in holidays.KR(years=years))}
    lines = [json.dumps(e, ensure_ascii=False) for e in entries]
    (Path(__file__).resolve().parents[1] / "booktoss" / "data" / "visit_data.json").write_text(
        '{"calendar": ' + json.dumps(calendar) + ', "libraries": [\n' + ',\n'.join(lines) + '\n]}\n',
        encoding="utf-8",
    )
