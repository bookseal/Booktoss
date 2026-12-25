"""Search Seoul Metropolitan Library's public federated catalog."""

from dataclasses import dataclass
import json
from pathlib import Path
from time import monotonic, sleep, time_ns
from urllib.parse import urlsplit
from xml.etree import ElementTree

import requests

BASE_URL = "https://meta.seoul.go.kr/libseoul/index.php/"
SOURCE_URL = BASE_URL + "default_search"
PAGE_SIZE = 100
POLL_INTERVAL = 1.5
BATCH_TIMEOUT = 30
IDLE_TIMEOUT = 10
TARGETS = json.loads(Path(__file__).with_name("seoul_catalog_targets.json").read_text(encoding="utf-8"))["targets"]
REGIONS = tuple(dict.fromkeys(target["region"] for target in TARGETS))


class CatalogError(Exception):
    """The federation could not confirm a catalog response."""


@dataclass
class CatalogUpdate:
    target: dict
    books: list
    total: int
    error: str = ""


def search_params(query, targets, search_field="all"):
    return {
        "id": str(time_ns() // 10_000),
        "category1": {"all": "0", "title": "1", "author": "4"}[search_field], "category2": "0", "category3": "0",
        "text1": query, "text2": "", "text3": "",
        "op": "0", "op2": "0", "year1": "", "year2": "",
        "dbnum": " ".join(target["id"] for target in targets),
        "display": PAGE_SIZE, "recstart": 1, "sort": "rel",
    }


def request_xml(session, action, params, read_timeout=12):
    try:
        response = session.get(BASE_URL + "ajax/engine/" + action, params=params, timeout=(5, read_timeout))
        response.raise_for_status()
        root = ElementTree.fromstring(response.content)
        if root.tag != "metaresult":
            raise ValueError("Unexpected XML root")
        return root
    except (requests.RequestException, ElementTree.ParseError, ValueError) as error:
        raise CatalogError("서울시 통합검색 응답을 확인하지 못했습니다.") from error


def safe_url(value):
    try:
        parts = urlsplit(value or "")
        if parts.scheme in {"https", "http"} and parts.hostname and not parts.username and not parts.password:
            return value
    except ValueError:
        pass
    return None


def parse_records(root, target):
    info = root.find("resultinfo")
    records = root.findall("./resultdata/record")
    try:
        total = int(info.get("total"))
        count = int(info.get("count"))
        if (info.text or "").strip() != "Success" or total < count or count != len(records):
            raise ValueError("Incomplete result")
    except (AttributeError, TypeError, ValueError) as error:
        raise CatalogError("서울시 통합검색 결과 형식을 확인하지 못했습니다.") from error

    books = []
    for record in records[:PAGE_SIZE]:
        if record.get("dbnum") != target["id"]:
            raise CatalogError("검색 대상과 응답 도서관이 일치하지 않습니다.")
        fields = {field.get("name"): field for field in record.findall("field")}

        def content(*names):
            for name in names:
                field = fields.get(name)
                if field is not None and (field.findtext("content") or "").strip():
                    return field.findtext("content").strip()
            return ""

        title = content("TITLE", "Title")
        if not title:
            raise CatalogError("도서 제목을 확인하지 못했습니다.")
        library = content("도서관")
        if not library and target["kind"] == "library":
            library = target["name"]
        detail = fields.get("TITLE")
        cover = safe_url(content("Image"))
        if cover and not cover.startswith("https:"):
            cover = None
        books.append({
            "title": title,
            "author": content("Author"),
            "year": content("PubYear", "Year", "PubDate", "PublishYear", "발행년도", "발행년"),
            "registration": content("RegNo", "AccessionNo", "등록번호"),
            "library": library,
            "room": content("Location", "Area"),
            "call_number": content("CallNo", "Call No"),
            "status": content("Loan") or "대출 상태 확인 불가",
            "cover_url": cover,
            "detail_url": safe_url(detail.findtext("url")) if detail is not None else None,
            "region": target["region"],
            "target_name": target["name"],
            "catalog_source": "seoul_meta",
        })
    return books, total


def search_batch(session, query, targets, search_field="all"):
    params = search_params(query, targets, search_field)
    pending = {target["id"]: target for target in targets}
    started = monotonic()
    deadline = started + BATCH_TIMEOUT
    last_progress = started
    try:
        first = request_xml(session, "deploy", params, read_timeout=10)
    except CatalogError:
        # The upstream may still have started the query even if deploy timed out.
        first = None
    last_progress = monotonic()
    if first is not None:
        records = first.findall("./resultdata/record")
        target_id = records[0].get("dbnum") if records else None
        if target_id in pending:
            target = pending[target_id]
            try:
                books, total = parse_records(first, target)
            except CatalogError:
                pass  # Retrieve the individual target after its status is confirmed.
            else:
                pending.pop(target_id)
                last_progress = monotonic()
                yield CatalogUpdate(target, books, total)

    while pending and monotonic() < deadline and monotonic() - last_progress < IDLE_TIMEOUT:
        try:
            check = request_xml(session, "check", {"id": params["id"]})
        except CatalogError:
            sleep(POLL_INTERVAL)
            continue
        for info in check.findall("dbinfo"):
            target_id = info.get("dbnum")
            if target_id not in pending or info.get("status") != "1":
                continue
            target = pending.pop(target_id)
            try:
                last_progress = monotonic()
                total = int(info.get("total", "-1"))
                if total < 0:
                    raise CatalogError("도서관 응답 상태를 확인하지 못했습니다.")
                if total == 0:
                    yield CatalogUpdate(target, [], 0)
                    continue
                result = request_xml(session, "search", {**params, "dbnum": target_id}, read_timeout=6)
                books, total = parse_records(result, target)
                yield CatalogUpdate(target, books, total)
            except (CatalogError, ValueError) as error:
                yield CatalogUpdate(target, [], 0, str(error))
            last_progress = monotonic()
            sleep(0.10)  # Cached result reads do not need to be sent at once.
        if pending:
            sleep(POLL_INTERVAL)
    for target in pending.values():
        yield CatalogUpdate(target, [], 0, "응답 대기 시간 초과 또는 확인 실패")


def search_all(query, targets=TARGETS, on_batch=None, search_field="all"):
    """Yield one verified catalog result at a time, in portal-sized batches."""
    with requests.Session() as session:
        session.headers.update({"X-Requested-With": "XMLHttpRequest", "Referer": SOURCE_URL})
        # The portal supports up to 30 sources per request. Limit each batch
        # to 25 and preserve the selected order.
        batches = [targets[index:index + 25] for index in range(0, len(targets), 25)]
        for index, batch in enumerate(batches):
            if index:
                sleep(2)
            if on_batch:
                on_batch(batch)
            yield from search_batch(session, query, batch, search_field)
