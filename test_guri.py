from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

import requests

from gyeonggi_catalog import TARGETS, guri_search_link, search_city


def test_guri_retries():
    target = next(t for t in TARGETS if t["id"] == "guri")
    for error, count, label in [
        (requests.ReadTimeout, 2, "응답 대기"),
        (requests.ConnectTimeout, 2, "접속 시간"),
        (requests.exceptions.SSLError, 1, "인증서"),
    ]:
        with patch("requests.Session.get", side_effect=error()) as get:
            assert label in search_city("파친코", target).error
            assert get.call_count == count


def test_direct_search():
    link = urlsplit(guri_search_link("한강 & 소설", "author"))
    assert link.hostname == "www.gurilib.go.kr"
    assert parse_qs(link.query)["searchAdvAuthor"] == ["한강 & 소설"]
