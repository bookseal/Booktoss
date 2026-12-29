"""Bounded background search jobs shared by Streamlit sessions."""

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from threading import Lock
from time import monotonic, sleep
from datetime import datetime, timezone

import logging

from booktoss.search import search_health
from booktoss.catalogs import seoul_catalog
from booktoss.catalogs import gyeonggi_catalog
from booktoss.catalogs import gyeonggi_education
from booktoss.catalogs import daejeon_catalog
from booktoss.catalogs import busan_catalog
from booktoss.catalogs import national_catalog
from booktoss.catalogs import regional_catalog
from booktoss.catalogs import daegu_catalog
from booktoss.locations.library_directory import find_library, distance_km, nearby_regions, NEARBY_RADIUS_KM

SEOUL_TARGETS = tuple(seoul_catalog.TARGETS)
GYEONGGI_TARGETS = gyeonggi_catalog.TARGETS + gyeonggi_education.TARGETS
GYEONGGI_REGIONS = tuple(dict.fromkeys(target["region"] for target in GYEONGGI_TARGETS))
TARGETS = SEOUL_TARGETS + GYEONGGI_TARGETS + (daejeon_catalog.TARGET, busan_catalog.TARGET)
REGIONS = tuple(dict.fromkeys(target["region"] for target in TARGETS))
SEARCH_FIELDS = {"all": "전체", "title": "서명", "author": "저자명"}
SEARCH_RADII = (NEARBY_RADIUS_KM, 10, 15)


def targets_for_origin(origin, radius=NEARBY_RADIUS_KM, previous=(), include_http=False):
    """Reuse regional responses and request only new targets when expanding."""
    regions = nearby_regions(origin, REGIONS, radius)
    seen = {target["id"] for target in previous}
    selected = []
    for target in TARGETS:
        if target["id"] in seen:
            continue
        if target["id"] == "busan":
            if target["region"] in regions:
                prior_codes = {code for item in previous if item["region"] == target["region"]
                               for code in item["codes"].split(",")}
                batch = busan_catalog.nearby_target(origin, radius, prior_codes)
                if batch["codes"]:
                    selected.append(batch)
        elif target.get("kind") == "district" or target.get("provider") == "city":
            if target["region"] in regions:
                selected.append(target)
        else:
            branch = find_library(target["region"], target["name"])
            distance = distance_km(branch, origin)
            if distance is not None and distance <= radius:
                selected.append(target)
    # Each Daegu request contains only new branches. The union catalog returns
    # national holdings once, then the UI filters the same records by radius.
    excluded = {code for t in previous if t.get("provider") == "daegu" for code in t["codes"].split(",")}
    codes = ",".join(code for code, row in daegu_catalog.BY_CODE.items()
                     if code not in excluded and distance_km(row, origin) <= radius)
    if codes:
        selected.append(dict(daegu_catalog.TARGET, id="daegu:" + codes, codes=codes))
    if national_catalog.TARGET["id"] not in seen and any(
        distance_km(row, origin) <= radius for row in national_catalog.nearby_branches(origin, radius)
    ):
        selected.append(national_catalog.TARGET)
    selected.extend(regional_catalog.nearby_targets(origin, radius, previous, include_http))
    order = {region: index for index, region in enumerate(regions)}
    return tuple(sorted(selected, key=lambda target: order.get(target["region"], len(order))))


@dataclass
class SearchJob:
    query: str
    targets: tuple
    search_field: str = "all"
    lock: Lock = field(default_factory=Lock)
    updates: list = field(default_factory=list)
    active_targets: set = field(default_factory=set)
    start_times: dict = field(default_factory=dict)
    preview: object | None = None
    started: float | None = None
    first_result: float | None = None
    finished: float | None = None
    checked_at: datetime | None = None

    def snapshot(self):
        with self.lock:
            return self.updates + ([self.preview] if self.preview else []), self.started, self.first_result, self.finished, self.checked_at, set(self.active_targets)

    def start_targets(self, targets):
        with self.lock:
            for target in targets:
                self.start_times[target["id"]] = monotonic()
                self.active_targets.add(target["id"])

    def preview_national(self, books):
        with self.lock:
            if books and self.first_result is None:
                self.first_result = monotonic()
            self.preview = seoul_catalog.CatalogUpdate(national_catalog.TARGET, books, len(books))

    def add(self, update):
        for book in update.books:
            if "branch" not in book:
                book["branch"] = find_library(book["region"], book["library"])
        with self.lock:
            if update.target.get("provider") == "national":
                self.preview = None
            start = self.start_times.pop(update.target["id"], None)
            if start is not None:
                search_health.record(update, monotonic() - start)
            self.active_targets.discard(update.target["id"])
            self.updates.append(update)
            if update.books and self.first_result is None:
                self.first_result = monotonic()


def run_job(job):
    with job.lock:
        job.started = monotonic()
    seoul_targets = [target for target in job.targets if target.get("provider", "seoul") == "seoul"]
    city_targets = [target for target in job.targets if target.get("provider") in ("city", "daegu")]
    education_targets = [target for target in job.targets if target.get("provider") == "education"]

    def search_seoul():
        for update in seoul_catalog.search_all(job.query, seoul_targets, on_batch=job.start_targets, search_field=job.search_field):
            job.add(update)

    def search_national():
        job.start_targets([national_catalog.TARGET])
        job.add(national_catalog.search(job.query, job.search_field, job.preview_national))

    def search_regional(target):
        job.start_targets([target])
        job.add(regional_catalog.search(job.query, target, job.search_field))

    def search_city(target):
        job.start_targets([target])
        catalog = {"대구광역시": daegu_catalog, "대전광역시": daejeon_catalog, "부산광역시": busan_catalog}.get(target["region"], gyeonggi_catalog)
        job.add(catalog.search_city(job.query, target, job.search_field))

    def search_education():
        # Education catalogs share one host, so query them sequentially.
        for target in education_targets:
            job.start_targets([target])
            job.add(gyeonggi_education.search_education(job.query, target, job.search_field))

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(search_city, target) for target in city_targets]
            futures.extend(pool.submit(search_regional, target) for target in job.targets
                           if target.get("provider") == "regional")
            if national_catalog.TARGET in job.targets:
                futures.append(pool.submit(search_national))
            if seoul_targets:
                futures.append(pool.submit(search_seoul))
            if education_targets:
                futures.append(pool.submit(search_education))
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as error:
                    logging.error("Catalog search worker failed (%s)", type(error).__name__)
    finally:
        seen = {update.target["id"] for update in job.snapshot()[0]}
        for target in job.targets:
            if target["id"] not in seen:
                job.add(seoul_catalog.CatalogUpdate(target, [], 0, "응답을 확인하지 못했습니다."))
        with job.lock:
            job.finished = monotonic()
            job.checked_at = datetime.now(timezone.utc)


class SearchJobs:
    """Coalesce identical searches and limit outstanding jobs and cache size."""

    def __init__(self):
        self.lock = Lock()
        self.jobs = OrderedDict()
        # A single search job runs at once; up to two new searches may queue.
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.last_finish = 0.0

    def _run(self, job):
        remaining = self.last_finish + 3 - monotonic()
        if remaining > 0:
            sleep(remaining)
        try:
            run_job(job)
        finally:
            self.last_finish = monotonic()

    def get_or_start(self, query, targets, search_field="all"):
        jobs = self.get_many([query], targets, search_field)
        return jobs[0] if jobs else None

    def get_many(self, queries, targets, search_field="title"):
        """Reserve all missing jobs together so rejected searches leave no queued work."""
        targets = tuple(targets)
        ids = tuple(sorted(target["id"] for target in targets))
        keys = [(query, search_field, ids) for query in queries]
        with self.lock:
            now = monotonic()
            for key, job in list(self.jobs.items()):
                if job.finished is not None and (now - job.finished >= 60 or any(u.error for u in job.updates)):
                    self.jobs.pop(key)
            pending = sum(job.finished is None for job in self.jobs.values())
            if pending + len(set(keys).difference(self.jobs)) > 3:
                return None
            for key in keys:
                if key not in self.jobs:
                    job = SearchJob(key[0], targets, search_field)
                    self.jobs[key] = job
                    self.pool.submit(self._run, job)
                self.jobs.move_to_end(key)
            while len(self.jobs) > 16:
                old = next(k for k, job in self.jobs.items() if job.finished is not None and k not in keys)
                self.jobs.pop(old)
            return tuple(self.jobs[key] for key in keys)
