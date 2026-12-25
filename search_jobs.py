"""Bounded background search jobs shared by Streamlit sessions."""

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from threading import Lock
from time import monotonic, sleep
from datetime import datetime, timezone

import logging

import seoul_catalog
import gyeonggi_catalog
import gyeonggi_education
import daejeon_catalog
import busan_catalog
from library_directory import find_library, distance_km, nearby_regions, NEARBY_RADIUS_KM

SEOUL_TARGETS = tuple(seoul_catalog.TARGETS)
GYEONGGI_TARGETS = gyeonggi_catalog.TARGETS + gyeonggi_education.TARGETS
GYEONGGI_REGIONS = tuple(dict.fromkeys(target["region"] for target in GYEONGGI_TARGETS))
TARGETS = SEOUL_TARGETS + GYEONGGI_TARGETS + (daejeon_catalog.TARGET, busan_catalog.TARGET)
REGIONS = tuple(dict.fromkeys(target["region"] for target in TARGETS))
SEARCH_FIELDS = {"all": "전체", "title": "서명", "author": "저자명"}
SEARCH_RADII = (NEARBY_RADIUS_KM, 10, 15)


def targets_for_origin(origin, radius=NEARBY_RADIUS_KM, previous=()):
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
    started: float | None = None
    first_result: float | None = None
    finished: float | None = None
    checked_at: datetime | None = None

    def snapshot(self):
        with self.lock:
            return list(self.updates), self.started, self.first_result, self.finished, self.checked_at, set(self.active_targets)

    def start_targets(self, targets):
        with self.lock:
            self.active_targets.update(target["id"] for target in targets)

    def add(self, update):
        for book in update.books:
            book["branch"] = find_library(book["region"], book["library"])
        with self.lock:
            self.active_targets.discard(update.target["id"])
            self.updates.append(update)
            if update.books and self.first_result is None:
                self.first_result = monotonic()


def run_job(job):
    with job.lock:
        job.started = monotonic()
    seoul_targets = [target for target in job.targets if target.get("provider", "seoul") == "seoul"]
    city_targets = [target for target in job.targets if target.get("provider") == "city"]
    education_targets = [target for target in job.targets if target.get("provider") == "education"]

    def search_seoul():
        for update in seoul_catalog.search_all(job.query, seoul_targets, on_batch=job.start_targets, search_field=job.search_field):
            job.add(update)

    def search_city(target):
        job.start_targets([target])
        catalog = {"대전광역시": daejeon_catalog, "부산광역시": busan_catalog}.get(target["region"], gyeonggi_catalog)
        job.add(catalog.search_city(job.query, target, job.search_field))

    def search_education():
        # Education catalogs share one host, so query them sequentially.
        for target in education_targets:
            job.start_targets([target])
            job.add(gyeonggi_education.search_education(job.query, target, job.search_field))

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(search_city, target) for target in city_targets]
            if seoul_targets:
                futures.append(pool.submit(search_seoul))
            if education_targets:
                futures.append(pool.submit(search_education))
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception:
                    logging.exception("Catalog search worker failed")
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
        targets = tuple(targets)
        cache_key = (query, search_field, tuple(sorted(target["id"] for target in targets)))
        with self.lock:
            now = monotonic()
            for key, job in list(self.jobs.items()):
                if job.finished is not None and now - job.finished >= 60:
                    self.jobs.pop(key)
            if cache_key in self.jobs:
                self.jobs.move_to_end(cache_key)
                return self.jobs[cache_key]
            if sum(job.finished is None for job in self.jobs.values()) >= 3:
                return None
            job = SearchJob(query, targets, search_field)
            self.jobs[cache_key] = job
            while len(self.jobs) > 16:
                key = next(key for key, value in self.jobs.items() if value.finished is not None)
                self.jobs.pop(key)
            self.pool.submit(self._run, job)
            return job
