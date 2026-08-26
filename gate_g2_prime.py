r"""G2' — cong trich dan phan ra theo khoan. PROTOCOL-D2-AMENDMENT-01.md.

Khac bo so sanh NOI o dung mot cho, va do la ca diem cua no: bo noi xoa marker
o hai phia roi vut ban do di, nen sau khi dat khong con biet model trich KHOAN
NAO. G2' giu ban do offset -> don vi, nen no vua chap nhan ghep khoan hop le,
vua NEU TEN cac khoan da duoc trich.

Khong goi API. Khong sua scoring.py. Bo so sanh chat van la chinh.

    python gate_g2_prime.py
"""
from __future__ import annotations

import json
import random
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from generate import build_corpus_index, load_jsonl
from scoring import MIN_QUOTE_CHARS, classify, gate_checks, normalise_quote

DATA = Path(__file__).resolve().parent / "data"
OUT = Path("runs/d2/g2_prime_report.json")
SEED = 20260826
VI_LOWER = "a-zà-ỹ"

# Marker bi tach boi xuong dong: "2\n." -> "2." (1,8% kho, RESULTS-D2 muc 8)
_SPLIT_MARKER = re.compile(r"([0-9]{1,2}|[%s])\s*[\r\n]+\s*([.)])" % VI_LOWER)
# Marker o dau dong: khoan "1. " / diem "a) "
_UNIT_MARKER = re.compile(
    r"^[ \t]*((?:[0-9]{1,2}\s*[.)])|(?:[%s]\s*\)))[ \t]*" % VI_LOWER, re.MULTILINE)
_ALNUM = re.compile(r"[^0-9%s]" % VI_LOWER)


@dataclass(frozen=True)
class Unit:
    index: int
    kind: str          # "head" | "khoan" | "diem"
    marker: str        # chuan hoa, DUNG DE BAO CAO   ("4.")
    marker_raw: str    # nguyen van, DUNG DE TAI TAO  ("4 .")
    text: str


def _pre(t: str) -> str:
    """AMENDMENT-03: va marker bi tach. Ap GIONG HET cho ca quote lan than Dieu."""
    return _SPLIT_MARKER.sub(r"\1\2", t)


def _alnum(s: str) -> str:
    return _ALNUM.sub("", unicodedata.normalize("NFC", s).casefold())


def segment_article(body: str) -> list[Unit]:
    """Tach than Dieu thanh don vi. unit[0] = tieu de + phan dan (neu co)."""
    body = _SPLIT_MARKER.sub(r"\1\2", body)
    marks = list(_UNIT_MARKER.finditer(body))
    units: list[Unit] = [Unit(0, "head", "", "", body[:marks[0].start()] if marks else body)]
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        raw = m.group(1)
        marker = re.sub(r"\s+", "", raw)
        units.append(Unit(len(units), "diem" if marker[0].isalpha() else "khoan",
                          marker, raw, body[m.end():end]))
    return units


def join_units(units: list[Unit], keep_markers: bool
               ) -> tuple[str, list[tuple[int, int, int]]]:
    """Noi noi dung da chuan hoa, GIU ban do (start, end, unit_index).

    AMENDMENT-02: hai bien the tu CUNG mot danh sach don vi va CUNG mot ban do.
    `keep_markers=True`  -> joined_full, tai tao than Dieu (model giu marker)
    `keep_markers=False` -> joined_bare, bo marker        (model bo marker)
    """
    parts: list[str] = []
    spans: list[tuple[int, int, int]] = []
    pos = 0
    for u in units:
        raw = (u.marker_raw + " " + u.text) if (keep_markers and u.marker_raw) else u.text
        t = normalise_quote(raw)
        if not t:
            continue
        if parts:
            pos += 1                      # dau cach noi
        parts.append(t)
        spans.append((pos, pos + len(t), u.index))
        pos += len(t)
    return " ".join(parts), spans


def g2_prime(quote: str, body: str) -> dict:
    """Phan quyet G2'. Tra ve don vi da duoc trich - do la thu bo noi khong co."""
    q = normalise_quote(_pre(quote))
    if len(q) < MIN_QUOTE_CHARS:
        return {"ok": False, "reason": "quote_too_short", "units": [], "markers": []}
    units = segment_article(body)
    for mode, keep in (("full", True), ("bare", False)):
        joined, spans = join_units(units, keep)
        at = joined.find(q)
        if at < 0:
            continue
        lo, hi = at, at + len(q)
        covered = [i for (s, e, i) in spans if s < hi and e > lo]
        return {"ok": True, "reason": None, "match_mode": mode, "units": covered,
                "markers": [units[i].marker or "(tieu de)" for i in covered]}
    return {"ok": False, "reason": "quote_not_in_article", "match_mode": None,
            "units": [], "markers": []}


# ----------------------------------------------------------------- dot bien F2'
def mutate(quote: str, rng: random.Random) -> dict:
    words = quote.split()
    out: dict = {"SWAP": None, "DROP": None, "NUM": None, "SYN": None}
    if len(words) >= 4:
        i = rng.randrange(1, len(words) - 2)
        w = words[:]
        w[i], w[i + 1] = w[i + 1], w[i]
        out["SWAP"] = " ".join(w)
        cand = [j for j, x in enumerate(words) if len(x) >= 4]
        if cand:
            j = cand[len(cand) // 2]
            out["DROP"] = " ".join(words[:j] + words[j + 1:])
    digits = [k for k, c in enumerate(quote) if c.isdigit()]
    if digits:
        k = digits[len(digits) // 2]
        d = quote[k]
        out["NUM"] = quote[:k] + ("1" if d == "0" else str(int(d) - 1)) + quote[k + 1:]
    for a, b in (("và", "hoặc"), ("phải", "nên"), ("không", "chưa")):
        if re.search(r"\b%s\b" % a, quote):
            out["SYN"] = re.sub(r"\b%s\b" % a, b, quote, count=1)
            break
    return out


def main() -> int:
    corpus = load_jsonl(DATA / "corpus.jsonl")
    idx = build_corpus_index(corpus)

    # ---- S2: phan doan khong mat mat, tren TOAN BO kho -------------------
    s2_bad = []
    for p in corpus:
        units = segment_article(p["text"])
        rebuilt = _alnum("".join(u.marker_raw + u.text for u in units))
        if rebuilt != _alnum(_SPLIT_MARKER.sub(r"\1\2", p["text"])):
            s2_bad.append((p["doc_num"], p["article"]))
    print("S2  phan doan mat mat tren %d doan : %d   ky vong 0" % (len(corpus), len(s2_bad)))
    if s2_bad:
        print("S2 HONG:", s2_bad[:5])
        return 4

    recs = [r for r in load_jsonl(Path("runs/main/arm_a/records.jsonl"))
            if r.get("repair_attempt") == 0 and r.get("generation_role") == "main"]

    # ---- S1: G2' phai la tap cha thuc su cua G2 chat ---------------------
    strict_pass, s1_bad, targets = 0, [], []
    for r in recs:
        lab = classify(r, idx)
        ck = gate_checks(lab, r)
        ev, ps = lab["evidence"], lab["passage"]
        if ck["G2_quote_match"]:
            strict_pass += 1
            if not g2_prime(ev["quote"], ps["text"])["ok"]:
                s1_bad.append(r["qid"])
        elif ck["G2_reason"] == "quote_not_in_passage":
            targets.append((r["qid"], ev["quote"], ps["text"]))
    print("S1  dat CHAT nhung G2' tu choi     : %d / %d   ky vong 0"
          % (len(s1_bad), strict_pass))
    if s1_bad:
        print("S1 HONG:", s1_bad[:5])
        return 3

    # ---- H-G2' -----------------------------------------------------------
    accepted, unit_counts, modes = [], Counter(), Counter()
    for qid, quote, body in targets:
        v = g2_prime(quote, body)
        if v["ok"]:
            accepted.append((qid, quote, body))
            unit_counts[len(v["units"])] += 1
            modes[v["match_mode"]] += 1
    accept_rate = len(accepted) / len(targets) if targets else 0.0

    # ---- F1' doi chung am ------------------------------------------------
    rng = random.Random(SEED)
    decoys = rng.sample(corpus, 500)
    decoy_pass = decoy_trials = 0
    for _, quote, _ in accepted:
        for d in rng.sample(decoys, 20):
            decoy_trials += 1
            if g2_prime(quote, d["text"])["ok"]:
                decoy_pass += 1
    decoy_rate = decoy_pass / decoy_trials if decoy_trials else 0.0

    # ---- F2' kiem dot bien ----------------------------------------------
    rng2 = random.Random(SEED)
    mut_pass, mut_total, skipped = Counter(), Counter(), Counter()
    for _, quote, body in accepted:
        for code, m in mutate(quote, rng2).items():
            if m is None or m == quote:
                skipped[code] += 1
                continue
            mut_total[code] += 1
            if g2_prime(m, body)["ok"]:
                mut_pass[code] += 1
    tot, psd = sum(mut_total.values()), sum(mut_pass.values())
    mut_rate = psd / tot if tot else 0.0

    f1 = decoy_rate > 0.001
    f2 = mut_rate > 0.05
    report = {
        "protocol": "PROTOCOL-D2-AMENDMENT-01.md",
        "self_checks": {"S1_superset_of_strict": True, "S2_segmentation_lossless": True},
        "population_strict_failures": len(targets),
        "g2_prime_accepted": len(accepted),
        "accept_rate": round(accept_rate, 4),
        "threshold_registered": 0.70,
        "H_G2_prime_supported": accept_rate >= 0.70,
        "still_rejected": len(targets) - len(accepted),
        "units_per_quote": {str(k): v for k, v in sorted(unit_counts.items())},
        "match_mode": dict(modes),
        "F1_prime_decoy": {"trials": decoy_trials, "passed": decoy_pass,
                           "rate": round(decoy_rate, 6), "threshold": 0.001, "fired": f1},
        "F2_prime_mutation": {
            "by_code": {c: {"tested": mut_total[c], "accepted": mut_pass[c],
                            "skipped": skipped[c]} for c in ("SWAP", "DROP", "NUM", "SYN")},
            "tested": tot, "accepted": psd, "rate": round(mut_rate, 6),
            "threshold": 0.05, "fired": f2},
        "VERDICT": ("BAC BO: " + ("F1' " if f1 else "") + ("F2' " if f2 else "") + "kich hoat"
                    if (f1 or f2) else
                    "G2' qua S1, S2, F1', F2'; H-G2' %s nguong 70%%"
                    % ("DAT" if accept_rate >= 0.70 else "TRUOT")),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
