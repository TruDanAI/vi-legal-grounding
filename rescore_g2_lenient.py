"""P-D2 / H-G2 — bo so sanh G2 NOI, chay lai tren ban ghi DA TRA TIEN. $0.

PROTOCOL-D2.md muc 4. Bo so sanh CHAT cua `scoring.py` van la CHINH; day la bo
PHU, bao cao canh nhau, KHONG thay the, KHONG viet lai so nao cua RESULTS-D1.

Luat da dang ky truoc (PROTOCOL-D2.md muc 4):
    normalise_quote_lenient(t) = normalise_quote(t) sau khi xoa so thu tu khoan/diem
                                 o dau moi doan: ^\s*(\d+|[a-zăâđêôơư])\s*[.)]\s*
                                 ap dung cho CA quote LAN than Dieu truoc khi so.

Phan chung F1: neu noi long lam lot mot trich dan ma quote THAT SU khong co trong
than Dieu, bo so sanh noi bi bac bo hoan toan.

    python rescore_g2_lenient.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from generate import build_corpus_index
from scoring import MIN_QUOTE_CHARS, classify, load_jsonl, normalise_quote

DATA = Path(__file__).resolve().parent / "data"
RECORDS = Path("runs/main/arm_a/records.jsonl")
OUT = Path("runs/d2/g2_lenient_rescore.json")

# So thu tu khoan/diem o DAU mot doan. Chi dau doan: "2. ", "a) ", "d) ".
MARKER = re.compile(r"(?:(?<=^)|(?<=[.;:\n] ))\s*(?:\d{1,2}|[a-zăâđêôơư])\s*[.)]\s*")
ALPHA_ONLY = re.compile(r"[^0-9a-zàáâãèéêìíòóôõùúăđĩũơưăạảấầẩẫậắằẳẵặẹẻẽếềể"
                        r"ễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹý]+")


def normalise_quote_lenient(text: str) -> str:
    return MARKER.sub(" ", normalise_quote(text)).replace("  ", " ").strip()


def alpha_only(text: str) -> str:
    """Chi giu ky tu chu/so. Dung cho phan chung F1: mot trich dan nguyen van that
    thi noi dung chu cai cua no van phai nam trong than Dieu, du bo het so va dau."""
    return ALPHA_ONLY.sub("", normalise_quote(text))


def main() -> int:
    if not RECORDS.is_file():
        print("thieu %s" % RECORDS, file=sys.stderr)
        return 2
    corpus_index = build_corpus_index(load_jsonl(DATA / "corpus.jsonl"))
    records = [r for r in load_jsonl(RECORDS) if r.get("repair_attempt") == 0]

    strict_fail, lenient_fail, flips, unsafe = 0, 0, [], []
    for rec in records:
        labelled = classify(rec, corpus_index)
        ev, passage = labelled["evidence"], labelled["passage"]
        if ev is None or passage is None:
            continue                       # G1/parse, khong thuoc pham vi H-G2
        q, body = normalise_quote(ev["quote"]), normalise_quote(passage["text"])
        if len(q) < MIN_QUOTE_CHARS or q in body:
            continue                       # quote_too_short hoac da dat CHAT
        strict_fail += 1

        ql, bodyl = normalise_quote_lenient(ev["quote"]), normalise_quote_lenient(passage["text"])
        if len(ql) >= MIN_QUOTE_CHARS and ql in bodyl:
            flips.append(rec["qid"])
            # F1: trich dan nguyen van that -> noi dung chu cai van phai nam trong than Dieu
            if alpha_only(ev["quote"]) not in alpha_only(passage["text"]):
                unsafe.append(rec["qid"])
        else:
            lenient_fail += 1

    drop = (len(flips) / strict_fail) if strict_fail else 0.0
    report = {
        "protocol": "PROTOCOL-D2.md muc 4 (H-G2)",
        "population": "attempt-0 cua Arm A P-D1, n=%d" % len(records),
        "comparator_primary": "strict (scoring.normalise_quote) - KHONG doi",
        "comparator_secondary": "lenient (xoa so thu tu khoan/diem hai phia)",
        "quote_not_in_passage_strict": strict_fail,
        "quote_not_in_passage_lenient": lenient_fail,
        "flipped_to_pass": len(flips),
        "reduction": round(drop, 4),
        "threshold_registered": 0.50,
        "H_G2_supported": drop >= 0.50,
        "F1_unsafe_flips": len(unsafe),
        "F1_fired": len(unsafe) > 0,
        "flip_qids_sample": flips[:15],
        "unsafe_qids": unsafe[:15],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in report.items():
        if not isinstance(v, list):
            print("%-32s %s" % (k, v))
    print("\n-> %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
