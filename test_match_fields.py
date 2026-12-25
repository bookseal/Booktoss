from match_fields import match_labels


def test_visible_fields():
    book = {"title": "한강의 이야기", "author": "한 강"}
    assert match_labels("한강", book) == ["제목 일치", "작가 일치"]
    assert match_labels("이야기", book) == ["제목 일치"]
    assert match_labels("한강", {"author": "한강"}) == ["작가 일치"]
    assert match_labels("미상", book) == ["기타 서지 정보"]
    assert match_labels(" ", book) == ["기타 서지 정보"]
