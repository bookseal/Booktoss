from naver_map import map_html


def test_map():
    html = map_html({"lat": 37.5, "lon": 127.1, "name": "</script>"}, 'a"&')
    assert "LatLng(37.5, 127.1)" in html
    assert "ncpKeyId=a%22%26" in html
    assert "new naver.maps.Marker" in html
    assert html.count("</script>") == 3
    for lat in (float("nan"), 100, "0;alert(1)"):
        try:
            map_html({"lat": lat, "lon": 127}, "x")
        except ValueError:
            continue
        raise AssertionError(lat)
