"""Bounded background search jobs shared by Streamlit sessions."""

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from queue import Queue
from threading import Lock
from time import monotonic, sleep
from datetime import datetime, timezone

import seoul_catalog
import gyeonggi_catalog
from library_directory import find_library, distance_km

TARGETS = list(seoul_catalog.TARGETS) + list(gyeonggi_catalog.TARGETS)
REGIONS = tuple(dict.fromkeys(target["region"] for target in TARGETS))
PREFERRED_REGIONS = ("강남구", "송파구", "성남시", "서초구", "하남시", "강동구", "광진구", "과천시")
REGIONS = PREFERRED_REGIONS + tuple(region for region in REGIONS if region not in PREFERRED_REGIONS)


@dataclass
class SearchJob:
    query: str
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
            book["distance_km"] = distance_km(book["branch"])
        with self.lock:
            self.active_targets.discard(update.target["id"])
            self.updates.append(update)
            if update.books and self.first_result is None:
                self.first_result = monotonic()


def run_job(job):
    with job.lock:
        job.started = monotonic()
    queue = Queue()
    seen = set()

    def search_seoul():
        try:
            for update in seoul_catalog.search_all(job.query, on_batch=job.start_targets):
                queue.put(update)
        finally:
            queue.put(None)

    def search_city(target):
        try:
            job.start_targets([target])
            queue.put(gyeonggi_catalog.search_city(job.query, target))
        finally:
            queue.put(None)

    # One Seoul federation and three independent city catalogs may be in flight.
    # No worker calls Streamlit APIs; the fragment reads snapshots of the job.
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            pool.submit(search_seoul)
            for target in gyeonggi_catalog.TARGETS:
                pool.submit(search_city, target)
            remaining = 1 + len(gyeonggi_catalog.TARGETS)
            while remaining:
                update = queue.get()
                if update is None:
                    remaining -= 1
                else:
                    seen.add(update.target["id"])
                    job.add(update)
    finally:
        for target in TARGETS:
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
        # A single citywide job runs at once; up to two new searches may queue.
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

    def get_or_start(self, query):
        with self.lock:
            now = monotonic()
            for key, job in list(self.jobs.items()):
                if job.finished is not None and now - job.finished >= 60:
                    self.jobs.pop(key)
            if query in self.jobs:
                self.jobs.move_to_end(query)
                return self.jobs[query]
            if sum(job.finished is None for job in self.jobs.values()) >= 3:
                return None
            job = SearchJob(query)
            self.jobs[query] = job
            while len(self.jobs) > 16:
                key = next(key for key, value in self.jobs.items() if value.finished is not None)
                self.jobs.pop(key)
            self.pool.submit(self._run, job)
            return job
