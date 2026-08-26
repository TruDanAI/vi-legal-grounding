r"""P-D2 — cham diem Arm A' theo dung luat da dang ky o PROTOCOL-D2.md.

Khong co thong ke nao duoc viet moi: bootstrap ba tang lay tu `scoring.py`
(RNG_SEED=20260823, RESAMPLES=1000). Nguong lay tu PROTOCOL-D2.md muc 3-5.

    python analyse_d2.py
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from generate import build_corpus_index, load_jsonl
from scoring import bootstrap_contrast, bootstrap_rate, build_units, rate

DATA = Path(__file__).resolve().parent / "data"
A_PRIME = Path("runs/d2/arm_a_prime/records.jsonl")
A_BASE = Path("runs/main/arm_a/records.jsonl")
OUT = Path("runs/d2/score_arm_a_prime.json")

DELTA_MIN_RATE = 0.05          # PROTOCOL-D2 muc 3
DELTA_MIN_H_A2 = 0.20
CIT_BASE = 821 / 899           # RESULTS-D1 muc 3, da cong bo
REFUSAL_BASE = 0.0

is_refusal = lambda u: u["label"] == "NO_CITATION"          # noqa: E731
is_cit = lambda u: u["label"] == "CIT"                      # noqa: E731


def hit_at5() -> dict[str, bool]:
    payload = json.loads((DATA / "retrieval_main.json").read_text(encoding="utf-8"))
    rows = payload["hits"]["word+weighted_a70|R0"]
    return {h["qid"]: (h["gold_index"] in h["ranked"]) for h in rows}


def claimable(effect: float, noise: float, delta_min: float) -> bool:
    return abs(effect) >= max(2 * noise, delta_min)


def main() -> int:
    idx = build_corpus_index(load_jsonl(DATA / "corpus.jsonl"))
    units = build_units(load_jsonl(A_PRIME), idx)
    main_u = [u for u in units if u["generation_role"] == "main"]
    assert len(main_u) == 899, len(main_u)

    labels = Counter(u["label"] for u in main_u)
    out: dict = {"protocol": "PROTOCOL-D2.md", "n_main": len(main_u),
                 "label_counts": dict(labels)}

    # ---- phan chung truoc, truoc moi tuyen bo ---------------------------
    parse_fail_base = 3                       # RESULTS-D1 muc 3
    f3 = labels.get("PARSE_FAIL", 0) > 3 * parse_fail_base
    refusal = rate(main_u, is_refusal)
    f2 = refusal > 0.50
    out["falsifiers"] = {
        "F3_schema_broken": {"parse_fail": labels.get("PARSE_FAIL", 0),
                             "threshold": 3 * parse_fail_base, "fired": f3},
        "F2_prompt_encourages_refusal": {"refusal_rate": round(refusal, 4),
                                         "threshold": 0.50, "fired": f2},
    }
    if f3:
        print("F3 KICH HOAT: schema hong. Ha tang, khong phai du lieu. DUNG.")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        return 3

    # ---- san nhieu, do TRONG chinh arm nay (PROTOCOL-D2 muc 3) ----------
    sub = [u for u in units if u["qid"] in
           set(json.loads((DATA / "repeat_subset.json").read_text(encoding="utf-8"))["qids"])]
    per_run = {}
    for run_id in sorted({u["generation_run_id"] for u in sub}):
        g = [u for u in sub if u["generation_run_id"] == run_id]
        per_run[run_id] = {"n": len(g), "refusal": round(rate(g, is_refusal), 4),
                           "cit": round(rate(g, is_cit), 4)}
    noise_refusal = (max(v["refusal"] for v in per_run.values())
                     - min(v["refusal"] for v in per_run.values()))
    noise_cit = (max(v["cit"] for v in per_run.values())
                 - min(v["cit"] for v in per_run.values()))
    out["noise_floor"] = {"per_run": per_run, "refusal": round(noise_refusal, 4),
                          "cit": round(noise_cit, 4)}

    # ---- H-A1 ------------------------------------------------------------
    r_boot = bootstrap_rate(main_u, is_refusal)
    eff1 = refusal - REFUSAL_BASE
    thr1 = max(2 * noise_refusal, DELTA_MIN_RATE)
    out["H_A1"] = {"refusal_rate_A_prime": round(refusal, 4), "refusal_rate_A": REFUSAL_BASE,
                   "effect": round(eff1, 4), "ci": [r_boot["ci_low"], r_boot["ci_high"]],
                   "threshold": round(thr1, 4),
                   "supported": claimable(eff1, noise_refusal, DELTA_MIN_RATE)
                                and r_boot["ci_low"] > 0}

    # ---- H-A2: tu choi co dung cho khong --------------------------------
    hits = hit_at5()
    missed = [u for u in main_u if not hits[u["qid"]]]
    hitted = [u for u in main_u if hits[u["qid"]]]
    assert len(missed) == 70, "so cau truy hoi truot = %d, ky vong 70" % len(missed)
    c2 = bootstrap_contrast(missed, hitted, is_refusal)
    eff2 = rate(missed, is_refusal) - rate(hitted, is_refusal)
    out["H_A2"] = {"n_missed": len(missed), "n_hit": len(hitted),
                   "refusal_when_retrieval_missed": round(rate(missed, is_refusal), 4),
                   "refusal_when_retrieval_hit": round(rate(hitted, is_refusal), 4),
                   "effect": round(eff2, 4), "contrast": c2,
                   "threshold": round(max(2 * noise_refusal, DELTA_MIN_H_A2), 4),
                   "supported": claimable(eff2, noise_refusal, DELTA_MIN_H_A2)}

    # ---- H-A3: cai gia --------------------------------------------------
    cit = rate(main_u, is_cit)
    drop = CIT_BASE - cit
    thr3 = max(2 * noise_cit, DELTA_MIN_RATE)
    out["H_A3"] = {"cit_rate_A_prime": round(cit, 4), "cit_rate_A": round(CIT_BASE, 4),
                   "drop": round(drop, 4), "threshold": round(thr3, 4),
                   "cost_warning_fired": drop > thr3}

    # ---- H-A4: MO TA, khong tuyen bo ------------------------------------
    wda = labels.get("WDA", 0)
    out["H_A4_descriptive_only"] = {
        "WDA_A_prime": wda, "WDA_A": 2, "n": len(main_u),
        "claim_gate_n>=10": wda >= 10,
        "note": "PROTOCOL-D2 muc 4: duoi 10/899 chi duoc noi 'khong tang toi muc do duoc'."}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
