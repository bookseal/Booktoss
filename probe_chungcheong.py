"""Read-only coverage and public search entry-point probe for BookToss #36."""
import argparse
from time import monotonic

from bs4 import BeautifulSoup
import requests

from library_directory import distance_km
from national_catalog import LIBRARIES
from station_directory import STATIONS, STATION_REGIONS

SOURCES = {
    "세종": ("세종", "", "https://lib.sejong.go.kr/main/site/search/bookSearch.do?manage_code=MS"),
    "청주": ("충북", "청주", "https://library.cheongju.go.kr/lib/front/"),
    "천안": ("충남", "천안", "https://alpasq.cheonan.go.kr/totalSearch"),
    "아산": ("충남", "아산", "https://lib.asan.go.kr/dls_le/index.php?mod=wdDataSearch"),
    "대전": ("대전", "", "https://www.u-library.kr/search/tot/result?st=KWRD&si=TOTAL&q=파친코"),
}


def nearby(city, radius=5):
    area, district, _ = SOURCES[city]
    branches = [b for b in LIBRARIES if b["area"] == area and b["district"].startswith(district)]
    for label, origin in STATIONS.items():
        if STATION_REGIONS[label] != area:
            continue
        within = [b for b in branches if distance_km(b, origin) <= radius]
        if within:
            yield label, within


def probe(url):
    start = monotonic()
    try:
        response = requests.get(url, timeout=(4, 10))
        response.raise_for_status()
        text = BeautifulSoup(response.content, "html.parser").get_text(strip=True)
        return (f"HTTP {response.status_code} {monotonic()-start:.1f}s "
                f"검색어 노출 {text.count('파친코')} · 대출가능 표기 {text.count('대출가능')}")
    except requests.RequestException as exc:
        return f"{type(exc).__name__} {monotonic()-start:.1f}s"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="공식 공개 진입 URL을 지역마다 한 번 조회")
    args = parser.parse_args()
    for city, (_, _, url) in SOURCES.items():
        points = list(nearby(city))
        keys = {(b["name"], b["address"]) for _, branches in points for b in branches}
        print(f"{city} · 같은 권역 역 {len(points)}개 · 5km 소장관 후보 {len(keys)}개")
        if args.live:
            print("  ", probe(url))
