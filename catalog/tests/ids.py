"""기능 ID · 테스트 ID 검사(공통). 파일만 읽는다.

매핑(notes/FEATURE_MAP.md)과 테스트 주석(테스트 바로 위 한 줄)이 어긋나는 곳을 잡는다.
test_N_ids.py가 IdChecks를 SimpleTestCase와 함께 상속해 실행한다. 규칙은 CLAUDE.md 「고유 ID」.
"""

import re
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAP = APP / "notes" / "FEATURE_MAP.md"
DOMAINS = "CATALOG|PRICING|PICKUP|COMMON"
TYPES = "FUNC|REG|INT|PERF"
FEATURE_ID = re.compile(rf"F-({DOMAINS})-(\d{{3}})")
TEST_ID = re.compile(rf"T-({DOMAINS})-(\d{{3}})-({TYPES})-\d{{3}}")
ANY_ID = re.compile(r"\b[FT]-[A-Z]+-[\w-]+")


def map_rows():
    """매핑의 기능 행: [(기능 ID, [(테스트 ID, 테스트 이름)], 읽지 못한 항목 목록)]."""
    rows = []
    for line in MAP.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| F-"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        pairs, bad = [], []
        for item in filter(None, (part.strip() for part in cells[3].split("<br>"))):
            match = re.fullmatch(r"(\S+)\s*→\s*(test_\w+)", item)
            if match:
                pairs.append((match.group(1), match.group(2)))
            else:
                bad.append(item)
        rows.append((cells[0], pairs, bad))
    return rows


def code_comments():
    """테스트 함수마다 (파일, 이름, 바로 위 주석의 ID 목록)."""
    found = []
    for file in sorted(APP.glob("*/tests/test_*.py")):
        lines = file.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            match = re.match(r"\s*def (test_\w+)\(", line)
            if not match:
                continue
            above = i - 1
            while above >= 0 and lines[above].strip().startswith("@"):
                above -= 1
            comment = lines[above].strip() if above >= 0 else ""
            ids = ANY_ID.findall(comment) if comment.startswith("#") else []
            found.append((file.relative_to(APP).as_posix(), match.group(1), ids))
    return found


class IdChecks:
    def test_ids_format(self):
        wrong = []
        for feature, pairs, bad in map_rows():
            if not FEATURE_ID.fullmatch(feature):
                wrong.append(f"매핑 기능 ID 형식: {feature}")
            wrong += [f"매핑 {feature} 테스트 칸을 읽지 못함: {item}" for item in bad]
            for test_id, _ in pairs:
                match = TEST_ID.fullmatch(test_id)
                if not match:
                    wrong.append(f"매핑 테스트 ID 형식: {test_id}")
                elif f"F-{match.group(1)}-{match.group(2)}" != feature:
                    wrong.append(f"매핑 {feature} 행의 테스트 ID가 다른 기능의 것: {test_id}")
        for file, name, ids in code_comments():
            wrong += [f"{file}:{name} 주석 ID 형식: {i}" for i in ids
                      if not (FEATURE_ID.fullmatch(i) or TEST_ID.fullmatch(i))]
        self.assertEqual(wrong, [], "; ".join(wrong))

    def test_ids_unique(self):
        rows = map_rows()
        in_map = [feature for feature, _, _ in rows] + [test_id for _, pairs, _ in rows for test_id, _ in pairs]
        in_code = [i for _, _, ids in code_comments() for i in ids if i.startswith("T-")]
        twice = [f"{where} 중복: {i}" for where, values in (("매핑", in_map), ("테스트 주석", in_code))
                 for i, count in Counter(values).items() if count > 1]
        self.assertEqual(twice, [], "; ".join(twice))

    # 테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 비교할 것이 없어 건너뛴다.
    # (docstring으로 쓰면 check.py가 실패 메시지를 읽지 못한다)
    def test_ids_match_map(self):
        rows = map_rows()
        self.assertTrue(rows, "매핑에 기능 행이 없다")
        comments = code_comments()
        mapped = {test_id: (feature, name) for feature, pairs, _ in rows for test_id, name in pairs}
        wrong = []
        for test_id, (feature, name) in mapped.items():
            if not any(n == name and test_id in ids and feature in ids for _, n, ids in comments):
                wrong.append(f"매핑 {test_id} → {name}: 그 ID({feature} · {test_id})를 주석에 적은 테스트가 없다")
        for file, name, ids in comments:
            for test_id in (i for i in ids if i.startswith("T-")):
                if test_id not in mapped or mapped[test_id][1] != name:
                    wrong.append(f"{file}:{name} 주석의 {test_id}가 매핑과 다르다")
        self.assertEqual(wrong, [], "; ".join(wrong))
