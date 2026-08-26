r"""P-D2 / H-G2 — bo so sanh G2 NOI, chay lai tren ban ghi DA TRA TIEN. $0.

PROTOCOL-D2.md muc 4. Bo so sanh CHAT cua `scoring.py` van la CHINH; day la bo
PHU, bao cao canh nhau, KHONG thay the, KHONG viet lai so nao cua RESULTS-D1.

Luat da dang ky truoc (PROTOCOL-D2.md muc 4):
    normalise_quote_lenient(t) = normalise_quote(t) sau khi xoa so thu tu khoan/diem
                                 o dau moi doan; ap dung cho CA quote LAN than Dieu.

Hai assert tu kiem chay TRUOC khi bao cao bat cu so nao:
  A1  Phep kiem CHAT phai tai lap dung con so DA CONG BO (221 quote_not_in_passage
      tren 899 don vi `generation_role == "main"`). Khong tai lap duoc thi khong
      co so nao o day co nghia -> dung.
  A2  `alpha_only` cua phan chung F1 phai dung tren MOI don vi DAT chat. Neu F1
      bao "khong an toan" ngay ca voi mot trich dan da khop nguyen van, thi F1
      hong, va phan quyet cua F1 vo nghia -> dung.

    python rescore_g2_lenient.py
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from generate import build_corpus_index, load_jsonl
from scoring import MIN_QUOTE_CHARS, classify, gate_checks, normalise_quote

DATA = Path(__file__).resolve().parent / "data"
RECORDS = Path("runs/main/arm_a/records.jsonl")
OUT = Path("runs/d2/g2_lenient_rescore.json")

PUBLISHED_STRICT_MAIN = 221      # RESULTS-D1 muc 4, va runs/main/score_arm_a.json

# So thu tu khoan/diem o DAU mot doan: "2. ", "a) ", "d) ".
MARKER = re.compile(r"(?:^|(?<=[.;:\n] ))\s*(?:\d{1,2}|[a-z\u00e0-\u1ef9])\s*[.)]\s+")


def normalise_quote_lenient(text: str) -> str:
    return re.sub(r"\s+", " ", MARKER.sub(" ", normalise_quote(text))).strip()


def alpha_only(text: str) -> str:
    """Chi giu chu va so, bo moi dau cau/khoang trang. Mot trich dan nguyen van
    that thi noi dung nay van phai nam trong than Dieu. Dung `str.isalnum` de khong
    phai liet ke tay bang chu tieng Viet (liet ke tay chinh la cho de sai)."""
    return "".join(c for c in unicodedata.normalize("NFC", normalise_quote(text))
                   if c.isalnum())


def scan(records: list[dict], corpus_index: dict) -> dict:
    strict_fail, lenient_fail, flips, unsafe, a2_violations = 0, 0, [], [], []
    for rec in records:
        labelled = classify(rec, corpus_index)
        checks = gate_checks(labelled, rec)
        ev, passage = labelled["evidence"], labelled["passage"]

        if checks["G2_quote_match"]:                      # DAT chat -> co so kiem A2
            if alpha_only(ev["quote"]) not in alpha_only(passage["text"]):
                a2_violations.append(rec["qid"])
            continue
        if checks["G2_reason"] != "quote_not_in_passage":  # ngoai pham vi H-G2
            continue

        strict_fail += 1
        ql = normalise_quote_lenient(ev["quote"])
        if len(ql) >= MIN_QUOTE_CHARS and ql in normalise_quote_lenient(passage["text"]):
            flips.append(rec["qid"])
            if alpha_only(ev["quote"]) not in alpha_only(passage["text"]):
                unsafe.append(rec["qid"])                  # F1
        else:
            lenient_fail += 1

    return {"n": len(records), "strict": strict_fail, "lenient": lenient_fail,
            "flipped": len(flips), "unsafe": len(unsafe),
            "reduction": round(len(flips) / strict_fail, 4) if strict_fail else 0.0,
            "flip_sample": flips[:10], "unsafe_sample": unsafe[:10],
            "a2_violations": len(a2_violations)}


def main() -> int:
    corpus_index = build_corpus_index(load_jsonl(DATA / "corpus.jsonl"))
    attempt0 = [r for r in load_jsonl(RECORDS) if r.get("repair_attempt") == 0]
    main_role = [r for r in attempt0 if r.get("generation_role") == "main"]

    primary = scan(main_role, corpus_index)      # dan so cua con so DA CONG BO
    allroles = scan(attempt0, corpus_index)      # bao cao them, khong dung de phan quyet

    print("A1  strict(main-role, n=%d) = %d   ky vong %d"
          % (primary["n"], primary["strict"], PUBLISHED_STRICT_MAIN))
    if primary["strict"] != PUBLISHED_STRICT_MAIN:
        print("A1 HONG: khong tai lap duoc con so da cong bo. DUNG.", file=sys.stderr)
        return 3
    print("A2  don vi DAT chat ma alpha_only van truot = %d   ky vong 0"
          % primary["a2_violations"])
    if primary["a2_violations"]:
        print("A2 HONG: phan chung F1 tu no da sai. Phan quyet F1 vo nghia. DUNG.",
              file=sys.stderr)
        return 4

    f1_fired = primary["unsafe"] > 0
    report = {
        "protocol": "PROTOCOL-D2.md muc 4 (H-G2) + muc 5 (F1)",
        "self_checks": {"A1_reproduces_published_strict": True,
                        "A2_alpha_only_sound": True},
        "comparator_primary_unchanged": "scoring.normalise_quote (strict)",
        "comparator_secondary": "lenient: xoa so thu tu khoan/diem hai phia",
        "primary_population": "attempt-0, generation_role=main, n=%d" % primary["n"],
        "quote_not_in_passage_strict": primary["strict"],
        "quote_not_in_passage_lenient": primary["lenient"],
        "flipped_to_pass": primary["flipped"],
        "reduction": primary["reduction"],
        "threshold_registered": 0.50,
        "H_G2_reduction_met": primary["reduction"] >= 0.50,
        "F1_unsafe_flips": primary["unsafe"],
        "F1_fired": f1_fired,
        "VERDICT": ("F1 KICH HOAT -> bo so sanh noi BI BAC BO hoan toan, "
                    "bat ke muc giam. Bo so sanh chat giu nguyen la duy nhat."
                    if f1_fired else
                    "F1 khong kich hoat; H-G2 %s nguong 50%%."
                    % ("DAT" if primary["reduction"] >= 0.50 else "TRUOT")),
        "all_roles_reference_only": {k: allroles[k] for k in
                                     ("n", "strict", "lenient", "flipped", "unsafe", "reduction")},
        "flip_qids_sample": primary["flip_sample"],
        "unsafe_qids_sample": primary["unsafe_sample"],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print()
    for k, v in report.items():
        if not isinstance(v, (list, dict)):
            print("%-30s %s" % (k, v))
    print("%-30s %s" % ("all_roles (tham khao)", report["all_roles_reference_only"]))
    print("\n-> %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
