# -*- coding: utf-8 -*-
"""Cổng chặn giữa các bước của lô chính. Không gọi API, không sửa gì.

    python validate_run.py --arm-a runs/main/arm_a/records.jsonl
    python validate_run.py --arm-a ... --arm-b runs/main/arm_b/records.jsonl
    python validate_run.py --judge runs/main/judge_c1/judge_records.jsonl --judge-n 3291

Đây là **kiểm thực thi**, không phải kiểm chất lượng: nó đếm bản ghi và kiểm định
danh, tuyệt đối không nhìn nhãn đúng/sai của model. Hỏng ở đây thì dừng, đừng chạy
tiếp sang Arm B/C trên một hiện vật thiếu.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

MAIN_N = 899
SUBSET_N = 99
EXPECTED_INITIAL = MAIN_N + SUBSET_N * 2       # 1 097


def load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def check(name: str, got, want) -> bool:
    ok = got == want
    print("  %-46s %-10s %s" % (name, got, "OK" if ok else "SAI, phai la %s" % (want,)))
    return ok


def validate_arm_a(rows: list[dict]) -> bool:
    print("\n=== Arm A: hien vat sinh ban dau ===")
    initial = [r for r in rows if r["repair_attempt"] == 0]
    by_role = collections.Counter(r["generation_role"] for r in initial)
    by_run = collections.Counter(r["generation_run_id"] for r in initial)
    keys = collections.Counter((r["qid"], r["generation_run_id"]) for r in initial)
    dupes = [k for k, n in keys.items() if n > 1]

    ok = all([
        check("tong ban ghi ban dau", len(initial), EXPECTED_INITIAL),
        check("moi ban ghi deu repair_attempt == 0", len(rows), len(initial)),
        check("role=main", by_role.get("main", 0), MAIN_N),
        check("role=reproducibility", by_role.get("reproducibility", 0), SUBSET_N * 2),
        check("run_id=1", by_run.get(1, 0), MAIN_N),
        check("run_id=2", by_run.get(2, 0), SUBSET_N),
        check("run_id=3", by_run.get(3, 0), SUBSET_N),
        check("khoa (qid, run_id) duy nhat", len(keys), EXPECTED_INITIAL),
        check("khoa hop thanh bi trung", len(dupes), 0),
    ])
    # Hai lượt lặp phải chạy ĐÚNG 99 qid đã đóng băng, không phải 99 qid bất kỳ.
    subset = json.loads((Path(__file__).with_name("data") / "repeat_subset.json")
                        .read_text(encoding="utf-8"))
    for run in (2, 3):
        got = {r["qid"] for r in initial if r["generation_run_id"] == run}
        ok &= check("run %d dung subset da dong bang" % run, got == set(subset["qids"]), True)
    fails = [r["qid"] for r in rows if r["error"] is not None]
    print("  %-46s %d" % ("loi API (ghi nhan, khong chan)", len(fails)))
    return ok


def validate_arm_b(rows: list[dict], base: list[dict]) -> bool:
    print("\n=== Arm B: quy dao cong + sua ===")
    by_unit = collections.defaultdict(list)
    for r in rows:
        by_unit[(r["qid"], r["generation_run_id"])].append(r)

    bad_a0 = [k for k, v in by_unit.items()
              if sum(1 for r in v if r["repair_attempt"] == 0) != 1]
    bad_a1 = [k for k, v in by_unit.items()
              if sum(1 for r in v if r["repair_attempt"] == 1) > 1]
    too_deep = [r["qid"] for r in rows if r["repair_attempt"] >= 2]
    # attempt1 chỉ được tồn tại khi attempt0 đã đòi sửa.
    orphan = []
    for k, v in by_unit.items():
        a0 = next((r for r in v if r["repair_attempt"] == 0), None)
        a1 = next((r for r in v if r["repair_attempt"] == 1), None)
        if a1 is not None and (a0 is None or a0["decision"] != "repair"):
            orphan.append(k)
    # Quỹ đạo đòi sửa mà thiếu attempt1 -> hiện vật THIẾU, không phải kết quả.
    missing = [k for k, v in by_unit.items()
               if any(r["repair_attempt"] == 0 and r["decision"] == "repair" for r in v)
               and not any(r["repair_attempt"] == 1 for r in v)]

    base_keys = {(r["qid"], r["generation_run_id"])
                 for r in base if r["repair_attempt"] == 0}
    return all([
        check("so quy dao", len(by_unit), len(base_keys)),
        check("dung mot attempt0 moi quy dao", len(bad_a0), 0),
        check("toi da mot attempt1 moi quy dao", len(bad_a1), 0),
        check("khong co attempt >= 2", len(too_deep), 0),
        check("attempt1 mo coi (attempt0 khong doi sua)", len(orphan), 0),
        check("quy dao doi sua nhung thieu attempt1", len(missing), 0),
        check("dung lai dung tap Arm A", set(by_unit) == base_keys, True),
    ])


def validate_judge(rows: list[dict], expected: int) -> bool:
    print("\n=== Arm C: hien vat cham ===")
    keys = collections.Counter(
        (r["qid"], r["generation_run_id"], r["judge_type"], r["judge_run_id"]) for r in rows)
    dupes = [k for k, n in keys.items() if n > 1]
    fails = [r for r in rows if not r["judge_parse_ok"]]
    api = [r for r in rows if r["error"] is not None]
    units = {(r["qid"], r["generation_run_id"]) for r in rows}
    print("  %-46s %d" % ("loi parse verdict (ghi nhan)", len(fails)))
    print("  %-46s %d" % ("loi API (ghi nhan)", len(api)))
    return all([
        check("tong ban ghi cham", len(rows), expected),
        check("khoa (qid, run, judge_type, judge_run) duy nhat", len(keys), expected),
        check("khoa cham bi trung", len(dupes), 0),
        check("don vi sinh duoc cham", len(units), EXPECTED_INITIAL),
    ])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--arm-a", type=Path)
    ap.add_argument("--arm-b", type=Path)
    ap.add_argument("--judge", type=Path)
    ap.add_argument("--judge-n", type=int, default=EXPECTED_INITIAL * 3)
    args = ap.parse_args()

    ok = True
    base = load(args.arm_a) if args.arm_a else []
    if args.arm_a:
        ok &= validate_arm_a(base)
    if args.arm_b:
        ok &= validate_arm_b(load(args.arm_b), base)
    if args.judge:
        ok &= validate_judge(load(args.judge), args.judge_n)

    print("\n%s" % ("TAT CA HOP LE" if ok else "HIEN VAT KHONG HOP LE -- DUNG"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
