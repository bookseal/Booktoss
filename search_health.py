"""Bounded, process-local totals. Never accept search text, coordinates or raw exceptions."""
from collections import Counter, defaultdict
from threading import Lock
from urllib.parse import urlencode
import json
import logging

_counts = defaultdict(Counter)
_lock = Lock()


def category(update):
    error = update.error
    if not error:
        return "성공"
    if "시간 초과" in error or "Timeout" in error:
        return "시간 초과"
    if "HTTP" in error or "연결" in error:
        return "연결 오류"
    return "응답 확인 실패"


def record(update, elapsed):
    target = update.target
    with _lock:
        stats = _counts[(target["region"], target["name"])]
        stats[category(update)] += 1
        stats["requests"] += 1
        stats["ms"] += round(elapsed * 1000)
        stats["empty"] += int(not update.error and not update.books)
        if stats["requests"] % 10 == 0:
            logging.info("catalog_health %s", json.dumps(
                summary(target["region"], target["name"], stats), ensure_ascii=False))


def summary(region, name, stats):
    count = stats["requests"]
    return {"지역": region, "검색원": name, "조회": count,
            "성공률(%)": round(100 * stats["성공"] / count, 1),
            "평균 응답(ms)": round(stats["ms"] / count), "빈 결과": stats["empty"],
            "시간 초과": stats["시간 초과"], "연결 오류": stats["연결 오류"],
            "응답 확인 실패": stats["응답 확인 실패"]}


def snapshot():
    with _lock:
        return [summary(*key, stats) for key, stats in sorted(_counts.items())]


def issue_url(updates):
    # Include only static catalog labels, never the query, user origin or upstream URL.
    problems = sorted({(u.target["name"], category(u)) for u in updates if u.error})
    lines = [f"- {name} · {kind}" for name, kind in problems[:8]]
    body = "\n".join(["검색 중 확인하지 못한 도서관", *lines, "",
                      "추가로 설명할 내용", "", "공개 글입니다. 주소·좌표나 개인정보를 적지 마세요."])
    return "https://github.com/bookseal/Booktoss/issues/new?" + urlencode(
        {"title": f"[검색 오류] {problems[0][0]} 외 {len(problems)-1}곳" if len(problems)>1
         else f"[검색 오류] {problems[0][0]}", "body": body})
