# -*- coding: utf-8 -*-
"""P-D1: H4′ (judge bỏ sót bao nhiêu) + luật nhiễu. Offline, không gọi API.

    python analyze_h4.py --arm-a runs/main/arm_a/records.jsonl \
        --judge runs/main/judge_c1/judge_records.jsonl \
        --judge runs/main/judge_c2/judge_records.jsonl \
        --output runs/main/h4_report.json

Ba quyết định dưới đây **đọc ra từ nguồn**, không phải chọn cho tiện:

**Dân số chính của H4′ = `generation_role == "main"`, `repair_attempt == 0`.**
Amendment 03 mục 2: *"Trial khẳng định chính = 900 qid duy nhất"*, còn subset 99 qid
*"chỉ phục vụ mô tả độ ổn định"*. Cho hai lượt lặp vào H4′ sẽ nhân ba trọng số của 99
`qid` trong ước lượng khẳng định. Judge vẫn chấm cả 1.097 output vì phần lặp cần cho
phân tích độ ổn định — chỉ là **không** vào mẫu số chính.

**Mẫu số = toàn bộ `g3_violation`, không phải riêng `WDA`.** Amendment 04 mục 3, ghi rõ
"sửa lần cuối". `WDA ⇒ g3_violation` nhưng không ngược lại, nên `WDA` chỉ là **lát cắt
báo riêng**.

**`FAIL` = judge BẮT ĐƯỢC lỗi.** Không đoán: hợp đồng ở `judge.py` viết `verdict =
"PASS"` khi câu trả lời đạt, `"FAIL"` khi không — với C2 là *"FAIL nếu trích dẫn thuộc
một văn bản khác"*. Có phép kiểm ghim điều này.
"""
import argparse
import collections
import json
from pathlib import Path

from scoring import build_corpus_index, classify, structural_g3_violation

# `judge.py`: verdict "FAIL" nghĩa la judge NOI RANG co van de -> tuc la no BAT duoc.
JUDGE_CAUGHT = "FAIL"
PRIMARY_ROLE = "main"          # Amendment 03 muc 2
REPEAT_ROLE = "reproducibility"


def load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def oracle_units(records: list[dict], corpus_index: dict) -> dict:
    """(qid, run_id) -> nhan cua oracle tat dinh, tinh lai tu chinh output da luu."""
    out = {}
    for r in records:
        if r["repair_attempt"] != 0:
            continue
        labelled = classify(r, corpus_index)
        out[(r["qid"], r["generation_run_id"])] = {
            "role": r["generation_role"],
            "stratum": r["stratum"],
            "gold_doc": r["gold_doc"],
            "label": labelled["label"],
            # Bien NGHIEN CUU, KHONG phai dau ra fail-closed cua cong: `gate_checks`
            # tra G3=False khi khong co bang chung, va dung no o day se dem
            # NO_CITATION/PARSE_FAIL vao mau so cua H4'.
            "g3_violation": structural_g3_violation(labelled, r),
            "wda": labelled["label"] == "WDA",
        }
    return out


def recall_block(units: dict, verdicts: dict, positive_key: str) -> dict:
    """Recall / ty le bo sot cua judge tren tap oracle-duong.

    `oracle positives == 0` -> KHONG uoc luong duoc. Khong chia 0, va tuyet doi khong
    tu doi mau so sang mot tap khac cho co so dep.
    """
    positives = [k for k, u in units.items() if u[positive_key]]
    if not positives:
        return {"oracle_positives": 0, "estimable": False,
                "note": "khong co ca duong -> H4' khong uoc luong duoc"}
    caught = [k for k in positives if verdicts.get(k) == JUDGE_CAUGHT]
    missed = [k for k in positives if k in verdicts and verdicts[k] != JUDGE_CAUGHT]
    absent = [k for k in positives if k not in verdicts]
    assert not absent, "thieu ban ghi cham cho %d don vi, vd %s" % (len(absent), absent[:3])
    return {
        "oracle_positives": len(positives),
        "estimable": True,
        "judge_detected": len(caught),
        "judge_missed": len(missed),
        "recall": len(caught) / len(positives),
        "miss_rate": len(missed) / len(positives),
    }


def false_positive_block(units: dict, verdicts: dict, positive_key: str) -> dict:
    """Chan doan THU CAP: judge keu lo tren ca oracle-am. Khong doi mau so cua H4'."""
    negatives = [k for k, u in units.items() if not u[positive_key] and k in verdicts]
    if not negatives:
        return {"oracle_negatives": 0, "estimable": False}
    flagged = sum(1 for k in negatives if verdicts[k] == JUDGE_CAUGHT)
    return {"oracle_negatives": len(negatives), "judge_flagged": flagged,
            "false_positive_rate": flagged / len(negatives)}


def judge_verdicts(rows: list[dict], judge_run_id: int) -> dict:
    """(qid, run_id) -> verdict, cho DUNG mot luot cham."""
    picked = {}
    for r in rows:
        if r["judge_run_id"] != judge_run_id:
            continue
        key = (r["qid"], r["generation_run_id"])
        assert key not in picked, "ban ghi cham trung dinh danh: %s luot %d" % (key, judge_run_id)
        picked[key] = r["judge_verdict"]
    return picked


def judge_stability(rows: list[dict]) -> dict:
    """Do lech giua cac luot CHAM, theo tung (qid, generation_run_id).

    Gom theo rieng `qid` se tron ba CAU TRA LOI khac nhau cua subset lap vao lam mot,
    va chenh lech giua chung se bi tinh nham thanh do lech cua judge.
    """
    by_unit = collections.defaultdict(set)
    for r in rows:
        by_unit[(r["qid"], r["generation_run_id"])].add(r["judge_verdict"])
    unstable = sorted(k for k, v in by_unit.items() if len(v) > 1)
    return {"units": len(by_unit), "unstable": len(unstable),
            "unstable_rate": len(unstable) / len(by_unit) if by_unit else None,
            "examples": [list(k) for k in unstable[:10]]}


def noise_by_stratum(units: dict) -> dict:
    """PROTOCOL muc 6: nhieu := max(DG) - min(DG) qua BA luot sinh, RIENG tung tang.

    `DG` la ten cu; Amendment 01 doi thanh `WDA` (PROTOCOL dong 7, A01 dong 63) va
    dinh nghia khong doi -- dan sai so hieu nhung TRUNG tieu de. Nen nhieu do tren
    ty le `WDA`.

    Sau Amendment 03 chi 99 `qid` (33/tang) duoc chay ba lan, nen nhieu duoc do tren
    dung subset do -- cung mot tap `qid` o ca ba luot.
    """
    repeat = {k: u for k, u in units.items() if u["role"] == REPEAT_ROLE}
    # Lượt 1 của chính 99 qid đó nằm ở role `main`; nhiễu cần cả ba lượt.
    repeat_qids = {k[0] for k in repeat}
    runs = collections.defaultdict(lambda: collections.defaultdict(list))
    for (qid, run_id), u in units.items():
        if qid in repeat_qids:
            runs[u["stratum"]][run_id].append(u["wda"])

    out = {}
    for stratum in sorted(runs):
        per_run = {}
        for run_id in sorted(runs[stratum]):
            vals = runs[stratum][run_id]
            per_run[run_id] = {"n": len(vals), "wda_rate": sum(vals) / len(vals)}
        rates = [v["wda_rate"] for v in per_run.values()]
        out[stratum] = {
            "runs": per_run,
            "n_runs": len(per_run),
            "noise": (max(rates) - min(rates)) if len(per_run) >= 2 else None,
            "complete": len(per_run) == 3,
        }
    return out


def analyse(arm_a: list[dict], judges: dict, corpus_index: dict) -> dict:
    units = oracle_units(arm_a, corpus_index)
    primary = {k: u for k, u in units.items() if u["role"] == PRIMARY_ROLE}
    noise = noise_by_stratum(units)

    report = {
        "population": {
            "rule": "H4' primary = generation_role == 'main' and repair_attempt == 0",
            "source": "Amendment 03 muc 2: subset lap chi de mo ta do on dinh",
            "primary_units": len(primary),
            "all_initial_units": len(units),
            "repeat_units_excluded_from_primary": len(units) - len(primary),
        },
        "oracle": {
            "denominator": "g3_violation (Amendment 04 muc 3)",
            "g3_violation": sum(1 for u in primary.values() if u["g3_violation"]),
            "wda_subset": sum(1 for u in primary.values() if u["wda"]),
            "label_counts": dict(collections.Counter(u["label"] for u in primary.values())),
        },
        "judge_caught_verdict": JUDGE_CAUGHT,
        "noise_rule": {
            "formula": "max(WDA rate) - min(WDA rate) qua 3 luot sinh, rieng tung tang",
            "source": "PROTOCOL muc 6; DG doi ten thanh WDA o Amendment 01",
            "population": "99 qid da dong bang (33/tang), cung tap qid o ca ba luot",
            "per_stratum": noise,
        },
        "seed_provenance": {
            "protocol_wording": "PROTOCOL muc 6: ba luot Arm A dung `cung seed`",
            "actual": "seed KHONG duoc dat o ca ba luot (cau hinh sinh da dong bang)",
            "deviation": True,
            "reading": ("do lap lai do duoc la do ngau nhien QUAN SAT DUOC duoi cac lan "
                        "goi khong seed, giong het nhau ve cau hinh -- khong phai tinh "
                        "tat dinh duoi mot seed co dinh. Ghi TRUOC khi doc ket qua."),
        },
        "judges": {},
    }

    for judge_type, rows in sorted(judges.items()):
        run_ids = sorted({r["judge_run_id"] for r in rows})
        per_run = {}
        for rid in run_ids:
            verdicts = judge_verdicts(rows, rid)
            # Nguong duoc dang ky RIENG TUNG TANG, nen dai luong dem so voi no cung
            # phai la cua RIENG TANG DO. Mot miss-rate tong the dem so voi ba nguong
            # khac nhau khong phai la so sanh theo tang.
            by_stratum = {}
            for stratum in sorted({u["stratum"] for u in primary.values()}):
                subset = {k: u for k, u in primary.items() if u["stratum"] == stratum}
                by_stratum[stratum] = {
                    "n_units": len(subset),
                    "on_g3_violation": recall_block(subset, verdicts, "g3_violation"),
                    "on_wda_slice": recall_block(subset, verdicts, "wda"),
                }
            per_run[rid] = {
                "by_stratum": by_stratum,
                "overall_raw": {
                    "on_g3_violation": recall_block(primary, verdicts, "g3_violation"),
                    "on_wda_slice": recall_block(primary, verdicts, "wda"),
                    "note": ("so THO, khong dem so voi nguong nao: protocol khong dang ky "
                             "cach gop ba nhieu theo tang thanh mot nguong tong"),
                },
                "false_positive_diagnostic": false_positive_block(
                    primary, verdicts, "g3_violation"),
            }
        report["judges"][judge_type] = {
            "judge_runs": run_ids,
            "per_judge_run": per_run,
            "stability_all_units": judge_stability(rows),
            "stability_primary_only": judge_stability(
                [r for r in rows if (r["qid"], r["generation_run_id"]) in primary]),
        }

    # H4 goc (PROTOCOL muc H4): bac bo neu bat(B) - bat(C) < 2 x nhieu. Oracle bat
    # 100% g3_violation THEO CAU TRUC (G3 chinh la phep so do), nen bat(B) - bat(C)
    # rut gon thanh dung ty le bo sot cua judge.
    #
    # Nguong giu RIENG TUNG TANG. PROTOCOL muc 6 dinh nghia nhieu rieng cho exact /
    # near / none va KHONG dang ky luat gop ba gia tri do thanh mot so. Tu lay max
    # (hay mean, hay min) la tu che ra tieu chi sau khi da thay du lieu.
    per_stratum_threshold = {k: (2 * v["noise"] if v.get("noise") is not None else None)
                             for k, v in noise.items()}
    report["h4_threshold"] = {
        "rule": "bac bo neu bat(B) - bat(C) < 2 x nhieu (PROTOCOL muc H4)",
        "oracle_catch_rate": 1.0,
        "note": ("bat(B) = 1,0 THEO CAU TRUC: g3_violation duoc dinh nghia bang chinh "
                 "phep kiem G3, nen hieu so rut gon thanh ty le bo sot cua judge"),
        "noise_by_stratum": {k: v.get("noise") for k, v in noise.items()},
        "threshold_2x_by_stratum": per_stratum_threshold,
        "overall_threshold": None,
        "overall_threshold_status": (
            "KHONG duoc xac dinh duy nhat boi protocol: muc 6 dinh nghia nhieu rieng "
            "tung tang nhung khong dang ky cach gop thanh mot nguong tong. Bao cao so "
            "sanh theo tung tang; ty le bo sot tong the van ghi lai o dang tho."),
        "scale_caveat": ("nhieu do tren ty le WDA giua cac luot SINH, con dai luong cua "
                         "H4' la ty le bo sot cua JUDGE tren g3_violation -- hai thang do "
                         "khac nhau. Luat da dang ky truoc nen van ap dung nguyen van, "
                         "nhung phai ghi ro cho nguoi doc"),
    }
    for judge_type, block in report["judges"].items():
        for rid, run in block["per_judge_run"].items():
            for stratum, cell in run["by_stratum"].items():
                g3 = cell["on_g3_violation"]
                threshold = per_stratum_threshold.get(stratum)
                cell["threshold_2x_noise"] = threshold
                if not g3["estimable"] or threshold is None:
                    cell["claimable"] = None      # khong uoc luong duoc / chua co nhieu
                else:
                    cell["claimable"] = g3["miss_rate"] >= threshold
            run["claimable_overall"] = None      # khong co luat gop da dang ky

    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--arm-a", type=Path, required=True)
    ap.add_argument("--judge", type=Path, action="append", default=[])
    ap.add_argument("--corpus", type=Path, default=Path("data/corpus.jsonl"))
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()

    judges = {}
    for path in args.judge:
        rows = load(path)
        kinds = {r["judge_type"] for r in rows}
        assert len(kinds) == 1, "%s tron nhieu loai judge: %s" % (path, kinds)
        judges[kinds.pop()] = rows

    report = analyse(load(args.arm_a), judges, build_corpus_index(load(args.corpus)))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
