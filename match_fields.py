"""Describe which visible catalog fields match an integrated query."""
from unicodedata import normalize


def compact(value):
    return "".join(normalize("NFKC", value or "").casefold().split())


def match_labels(query, book):
    needle = compact(query)
    fields = (("title", "제목 일치"), ("author", "작가 일치"))
    return [label for key, label in fields if needle and needle in compact(book.get(key))] or ["기타 서지 정보"]
