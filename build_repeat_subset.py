# -*- coding: utf-8 -*-
"""Đóng băng subset 99 `qid` chạy lặp, TRƯỚC lượt gọi API đầu tiên của lô chính.

    python build_repeat_subset.py --selfcheck   # kiểm, không ghi
    python build_repeat_subset.py               # ghi data/repeat_subset.json

Amendment 03 mục 2: `99 qid = 33/tầng`, chạy thêm **2 lượt** để mô tả độ ổn định
giữa các lượt sinh. Tổng lượt sinh = 899 + 99×2 = **1 097**.

Vì sao phải đóng băng TRƯỚC: chọn subset sau khi nhìn kết quả lô chính là chọn theo
kết quả — chính là lỗi mà cả thiết kế này đang tránh. Rút bằng seed cố định, từ danh
sách `qid` đã sắp xếp, nên ai chạy lại cũng ra đúng 99 `qid` đó.
"""
import argparse
import collections
import hashlib
import json
import random
from pathlib import Path

OUT = Path(__file__).with_name("data")
REPEAT_SEED = 20260824          # cố định trước khi gọi API lần đầu
PER_STRATUM = 33                # Amendment 03 mục 2
EXTRA_RUNS = 2                  # generation_run_id 2 và 3


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def draw(questions: list[dict], per_stratum: int, seed: int) -> list[str]:
    """Rút phân tầng, tất định. Sắp xếp trước khi rút — `set` không có thứ tự ổn định
    giữa các lần chạy, và rút từ một tập không thứ tự thì seed cũng vô nghĩa."""
    rnd = random.Random(seed)
    by_stratum = collections.defaultdict(list)
    for q in questions:
        by_stratum[q["stratum"]].append(q["qid"])
    picked = []
    for stratum in sorted(by_stratum):
        pool = sorted(by_stratum[stratum])
        assert len(pool) >= per_stratum, "tang %s chi co %d qid, can %d" % (
            stratum, len(pool), per_stratum)
        picked.extend(rnd.sample(pool, per_stratum))
    return sorted(picked)


def selfcheck(questions: list[dict], subset: list[str]) -> None:
    qids = {q["qid"]: q for q in questions}
    assert len(subset) == len(set(subset)), "qid trung trong subset"
    assert set(subset) <= set(qids), "subset chua qid khong co trong lo chinh"
    counts = collections.Counter(qids[q]["stratum"] for q in subset)
    assert set(counts.values()) == {PER_STRATUM}, "phan tang lech: %s" % dict(counts)
    assert len(subset) == PER_STRATUM * 3, "phai dung %d qid" % (PER_STRATUM * 3)
    # Rút lại bằng cùng seed phải ra y hệt — nếu không thì "đóng băng" là vô nghĩa.
    assert draw(questions, PER_STRATUM, REPEAT_SEED) == subset, "rut lai KHONG tat dinh"
    print("selfcheck OK: %d qid, %s, rut lai tat dinh" % (len(subset), dict(counts)))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selfcheck", action="store_true")
    args = ap.parse_args()

    questions = load_jsonl(OUT / "questions.jsonl")
    subset = draw(questions, PER_STRATUM, REPEAT_SEED)
    selfcheck(questions, subset)

    total = len(questions) + len(subset) * EXTRA_RUNS
    print("lo chinh   : %d qid  (generation_run_id=1, role=main)" % len(questions))
    print("subset lap : %d qid x %d luot them (run_id=2,3, role=reproducibility)"
          % (len(subset), EXTRA_RUNS))
    print("TONG luot sinh ban dau: %d" % total)
    if args.selfcheck:
        return 0

    payload = {
        "seed": REPEAT_SEED,
        "per_stratum": PER_STRATUM,
        "extra_runs": EXTRA_RUNS,
        "n": len(subset),
        "source_file": "questions.jsonl",
        "source_sha256": hashlib.sha256(
            (OUT / "questions.jsonl").read_bytes()).hexdigest(),
        "total_initial_generations": total,
        "rule": ("rut phan tang %d/tang bang random.Random(%d).sample tren danh sach qid "
                 "DA SAP XEP cua tung tang; dong bang TRUOC luot goi API dau tien"
                 % (PER_STRATUM, REPEAT_SEED)),
        "qids": subset,
    }
    payload["subset_sha256"] = hashlib.sha256(
        json.dumps(subset, ensure_ascii=False).encode("utf-8")).hexdigest()
    dest = OUT / "repeat_subset.json"
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    print("da ghi %s  (sha256 subset %s)" % (dest.name, payload["subset_sha256"][:16]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
