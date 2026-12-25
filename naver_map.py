"""Load Dynamic Map only on explicit request, using public branch coordinates."""
from math import isfinite
import os
from urllib.parse import quote

import streamlit as st
import streamlit.components.v1 as components


def map_html(branch, client_id):
    lat, lon = float(branch["lat"]), float(branch["lon"])
    if not (isfinite(lat) and isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid coordinates")
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8">
<style>body{{margin:0;font:14px system-ui}}#map{{height:300px}}</style>
<div id="map" role="region" aria-label="소장관 위치">지도를 불러오는 중입니다.</div>
<script>
function failed() {{
  document.getElementById("map").textContent = "지도를 불러오지 못했습니다. 도서 카드의 네이버 지도 링크를 이용하세요.";
}}
window.navermap_authFailure = failed;
</script>
<script src="https://oapi.map.naver.com/openapi/v3/maps.js?ncpKeyId={quote(client_id, safe='')}" onerror="failed()"></script>
<script>
try {{
  const center = new naver.maps.LatLng({lat}, {lon});
  const map = new naver.maps.Map("map", {{center, zoom: 16}});
  new naver.maps.Marker({{position: center, map}});
}} catch {{ failed(); }}
</script></html>"""


def branch_map(books, key):
    client_id = os.getenv("NAVER_MAP_CLIENT_ID", "").strip()
    if not client_id:
        return
    branches = {}
    for book in books:
        b = book.get("branch")
        if b and b.get("lat") is not None and b.get("lon") is not None:
            label = " · ".join(filter(None, (b["name"], b.get("address"))))
            branches[label] = b
    if not branches:
        return
    choice = st.selectbox("소장관 지도", list(branches), index=None,
                          placeholder="소장관을 선택하면 네이버 지도를 불러옵니다", key=key)
    if choice in branches:
        components.html(map_html(branches[choice], client_id), height=305)
