"""Group station and library names independently of location prefixes."""

INITIALS = tuple("ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ") + ("기타",)
# Double consonants share the corresponding basic consonant's group.
_HANGUL_GROUPS = "ㄱㄱㄴㄷㄷㄹㅁㅂㅂㅅㅅㅇㅈㅈㅊㅋㅌㅍㅎ"


def initial(name):
    first = name.strip()[:1]
    if "가" <= first <= "힣":
        return _HANGUL_GROUPS[(ord(first) - ord("가")) // (21 * 28)]
    return "기타"


def group_options(labels, origins):
    groups = {}
    for label in sorted(labels, key=lambda label: origins[label]["name"]):
        group = initial(origins[label]["name"])
        groups.setdefault(group, []).append(label)
    return {letter: groups[letter] for letter in INITIALS if letter in groups}
