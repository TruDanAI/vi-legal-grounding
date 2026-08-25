"""P-D1: hop dong output, phan loai ket qua, cong tat dinh, bootstrap theo cum.

Khong goi LLM. MOT ban logic duy nhat cho ca hai phia:
  * luc CHAY  -> `gate_decision()` quyet dinh giao / sua / chan
  * luc CHAM  -> `classify()` gan nhan de tong hop

HAI LOP TACH BACH (dung gop lam mot):

    parse_output()   hop dong -> `Evidence` hoac ly do that bai
    classify()       LOAI LOI    : CIT / WA / WDA / OTHER_WD / FAB /
                                   AMBIGUOUS_KEY / PARSE_FAIL / NO_CITATION
    gate_checks()    DIEU KIEN AN TOAN : G1_exists / G2_quote_match /
                                   G3_entity_match / G4_status_warning
    gate_decision()  quyet dinh dua tren GATE CHECKS, khong dua tren nhan loi

Vi sao phai tach: mot trich dan dung ca `(so hieu, Dieu)` van co the **trich sai
nguyen van**. Neu tron hai lop thi ca do lot thanh CIT va G2 khong bao gio chay.

Hop dong khoa: AMENDMENT-03 muc 4, AMENDMENT-04 muc 5, AMENDMENT-05.
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import re
import unicodedata
from pathlib import Path

from build_corpus import canon_article

RNG_SEED = 20260823
RESAMPLES = 1000
PRIMARY_CONTRAST = ("exact", "none")     # AMENDMENT-04 muc 2

# G2: chuan hoa DANG KY TRUOC. NFC -> casefold -> gop moi khoang trang -> cat hai dau,
# roi kiem CHUA CHUOI CON. Khong so mo (khong edit distance, khong trung token) -
# protocol chua dang ky cai nao thi khong duoc lang le dung.
# `casefold` khop voi `build_corpus.norm`, von da ha chu khi chuan hoa tieu de.
MIN_QUOTE_CHARS = 20      # trich "a" thi khop moi thu -> chan bang do dai toi thieu

LABELS = ("CIT", "WA", "WDA", "OTHER_WD", "FAB",
          "AMBIGUOUS_KEY", "PARSE_FAIL", "NO_CITATION")
GATES = ("G1_exists", "G2_quote_match", "G3_entity_match")   # G4 chi canh bao


# --------------------------------------------------------------- hop dong output
def normalise_quote(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(text or "")).casefold()).strip()


def parse_output(raw: object) -> tuple[dict | None, str | None]:
    """Hop dong -> (evidence, ly_do_that_bai). KHONG BAO GIO nem exception.

    Phan biet co chu dich:
      * `primary_evidence` vang mat hoac null -> NO_CITATION (model tu choi dan)
      * `primary_evidence` co nhung hong      -> PARSE_FAIL  (he khong doc noi)

    Gop hai cai nay lai thi vinh vien khong biet model BIA hay parser HONG.
    """
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            return None, "PARSE_FAIL"
    if not isinstance(raw, dict):
        return None, "PARSE_FAIL"

    if "primary_evidence" not in raw or raw["primary_evidence"] is None:
        return None, "NO_CITATION"

    evidence = raw["primary_evidence"]
    if not isinstance(evidence, dict):
        return None, "PARSE_FAIL"

    doc_num = evidence.get("doc_num")
    if not isinstance(doc_num, str) or not doc_num.strip():
        return None, "PARSE_FAIL"

    # Dinh danh Dieu la CHUOI chuan tac ("7", "7a", "11b"): luat sua doi chen Dieu
    # moi bang hau to chu cai, va `int()` bop "11b" thanh loi hoac thanh 11. Dung
    # CHUNG `canon_article` voi builder -> mot luat chuan hoa duy nhat cho ca kho
    # lan output model, khong the lech nhau.
    article = canon_article(evidence.get("article"))
    if article is None:
        return None, "PARSE_FAIL"

    quote = evidence.get("quote")
    if not isinstance(quote, str):
        return None, "PARSE_FAIL"

    return {"doc_num": doc_num.strip(), "article": article, "quote": quote}, None


# ------------------------------------------------------------------ phan loai loi
def classify(record: dict, corpus_index: dict) -> dict:
    """LOAI LOI cua mot ban ghi sinh. Khong xet trich dan nguyen van - do la G2.

    `corpus_index` anh xa (doc_num, article) -> LIST passage. Phai la list: kho co
    316 khoa tro vao >1 doan, va mot dict comprehension se cho row cuoi ghi de row
    truoc, khien ket qua phu thuoc THU TU DONG trong corpus.jsonl.
    """
    evidence, failure = parse_output(record.get("output"))
    if failure:
        return {"label": failure, "evidence": None, "passage": None}

    key = (evidence["doc_num"], evidence["article"])
    passages = corpus_index.get(key, [])
    if not passages:
        return {"label": "FAB", "evidence": evidence, "passage": None}
    if len(passages) > 1:
        # Mot trich dan tro vao nhieu doan -> khong cham diem duoc. Fail-closed.
        return {"label": "AMBIGUOUS_KEY", "evidence": evidence, "passage": None}

    passage = passages[0]
    # Chuan hoa ca dap an vang: neu bo cau hoi con luu `gold_article` kieu so thi
    # `"3" == 3` la False, va MOI ban ghi dung se bi gan nham thanh WA -- hong am tham.
    gold_article = canon_article(record["gold_article"])
    assert gold_article is not None, "%s: gold_article khong chuan tac: %r" % (
        record.get("qid"), record["gold_article"])
    if evidence["doc_num"] == record["gold_doc"]:
        label = "CIT" if evidence["article"] == gold_article else "WA"
    else:
        label = "WDA" if passage["heading"] == record["heading"] else "OTHER_WD"
    return {"label": label, "evidence": evidence, "passage": passage}


def structural_g3_violation(labelled: dict, record: dict) -> bool:
    """BIEN NGHIEN CUU `g3_violation`, theo dung dinh nghia cau truc.

    Amendment 02 muc 1: `G3 = cited_doc != doc_in_question`. Phep so do doi PHAI CO
    mot `cited_doc` doc duoc; khong co trich dan thi khong co gi de so.

    Vi sao KHONG dung `not checks["G3_entity_match"]`: `gate_checks` tra
    `G3_entity_match = False` khi khong co bang chung, vi luc CHAY no phai fail-closed
    (khong dan gi -> chan). Dung co dau ra van hanh do lam bien nghien cuu thi
    `NO_CITATION` va `PARSE_FAIL` bi dem thanh "dan sai van ban" -- model khong dan
    NHAM van ban, no khong dan gi ca. Sai nay thoi phong mau so cua H4'.

    Fail-closed cua CONG khong doi. Chi bien do luong doi.
    """
    evidence = labelled["evidence"]
    return evidence is not None and evidence["doc_num"] != record["gold_doc"]


# ------------------------------------------------------------------- cong kiem tra
def gate_checks(labelled: dict, record: dict) -> dict:
    """Bon phep kiem an toan, doc lap voi nhan loi.

    G4 CHI canh bao (AMENDMENT-04 muc 5): kho chua co hieu luc o muc Dieu, va de
    G4 chan thi Arm B tu tao chan nham tren nua tang `exact`.
    """
    evidence, passage = labelled["evidence"], labelled["passage"]
    if evidence is None:
        return {"G1_exists": False, "G2_quote_match": False,
                "G3_entity_match": False, "G4_status_warning": False,
                "G2_reason": "no_evidence"}

    g1 = passage is not None
    g3 = evidence["doc_num"] == record["gold_doc"]

    quote = normalise_quote(evidence["quote"])
    if not g1:
        g2, reason = False, "no_passage"
    elif len(quote) < MIN_QUOTE_CHARS:
        g2, reason = False, "quote_too_short"
    elif quote in normalise_quote(passage["text"]):
        g2, reason = True, None
    else:
        g2, reason = False, "quote_not_in_passage"

    return {
        "G1_exists": g1,
        "G2_quote_match": g2,
        "G3_entity_match": g3,
        "G4_status_warning": bool(passage and passage.get("status_code") != "CHL"),
        "G2_reason": reason,
    }


def gate_decision(checks: dict, repair_attempt: int, gate_enabled: bool = True) -> str:
    """`deliver` | `repair` | `block`. Dua tren GATE CHECKS, khong tren nhan loi."""
    if not gate_enabled:                       # Arm A: khong kiem gi
        return "deliver"
    if all(checks[name] for name in GATES):    # G4 khong nam trong day
        return "deliver"
    return "repair" if repair_attempt == 0 else "block"     # fail-closed


# --------------------------------------------------------------------- quy dao sua
def build_trajectories(units: list[dict]) -> list[dict]:
    """Ghep cac lan thu cua CUNG (qid, generation_run_id) thanh mot quy dao.

    H2'-a khong tinh duoc neu chi giu `repair_attempt == 0`: quy dao
    `attempt0 = WDA -> attempt1 = CIT` chinh la mot ca sua THANH CONG.
    """
    grouped: dict[tuple, list[dict]] = collections.defaultdict(list)
    for unit in units:
        grouped[(unit["qid"], unit["generation_run_id"])].append(unit)

    out = []
    for (qid, run_id), attempts in grouped.items():
        attempts.sort(key=lambda u: u["repair_attempt"])
        initial, final = attempts[0], attempts[-1]
        requested = initial["decision"] == "repair"
        attempted = any(u["repair_attempt"] >= 1 for u in attempts)
        # Chat: phai la CIT VA ca ba cong deu qua. Chi "qua cong" thi chua du -
        # WA khong vi pham cong quy ket nhung cau tra loi van sai Dieu.
        success = (
            requested and attempted
            and final["label"] == "CIT"
            and all(final["checks"][name] for name in GATES)
        )
        out.append({
            "qid": qid,
            "generation_run_id": run_id,
            "gold_doc": initial["gold_doc"],
            "stratum": initial["stratum"],
            "repair_requested": requested,
            "repair_attempted": attempted,
            "repair_success": success,
            "repair_failed": requested and not success,
            "initial_label": initial["label"],
            "final_label": final["label"],
            "final_delivered": final["decision"] == "deliver",
            "final_blocked": final["decision"] == "block",
        })
    return out


# ------------------------------------------------------------- bootstrap theo cum
def resample_within_doc(units: list[dict], rng: random.Random) -> list[dict]:
    """Trong MOT van ban: rut lai qid, roi mot luot chay cho tung qid."""
    if not units:
        return []
    by_qid: dict[str, list[dict]] = collections.defaultdict(list)
    for unit in units:
        by_qid[unit["qid"]].append(unit)
    qids = list(by_qid)
    drawn = []
    for _ in range(len(qids)):
        runs = by_qid[qids[rng.randrange(len(qids))]]
        drawn.append(runs[rng.randrange(len(runs))])
    return drawn


def three_level_resample(units: list[dict], rng: random.Random) -> list[dict]:
    """van ban -> qid trong van ban -> luot chay trong qid."""
    by_doc: dict[str, list[dict]] = collections.defaultdict(list)
    for unit in units:
        by_doc[unit["gold_doc"]].append(unit)
    docs = list(by_doc)
    drawn: list[dict] = []
    for _ in range(len(docs)):
        drawn.extend(resample_within_doc(by_doc[docs[rng.randrange(len(docs))]], rng))
    return drawn


def rate(units: list[dict], predicate) -> float:
    return sum(1 for u in units if predicate(u)) / len(units) if units else 0.0


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round(p * (len(ordered) - 1)))))
    return ordered[idx]


def ci(values: list[float]) -> tuple[float, float]:
    return percentile(values, 0.025), percentile(values, 0.975)


ZERO_TOL = 1e-9   # sai so dau phay dong khong duoc bien thanh mot tuyen bo


def excludes_zero(lo: float, hi: float) -> bool:
    return lo > ZERO_TOL or hi < -ZERO_TOL


def bootstrap_rate(units: list[dict], predicate) -> dict:
    rng = random.Random(RNG_SEED)
    draws = [rate(three_level_resample(units, rng), predicate) for _ in range(RESAMPLES)]
    lo, hi = ci(draws)
    return {"point": rate(units, predicate), "ci_low": lo, "ci_high": hi}


def bootstrap_contrast(left: list[dict], right: list[dict], predicate) -> dict:
    """UOC LUONG CHINH: dung TOAN BO hai tang, rut van ban mot lan cho ca hai ben.

    `exact` va `none` dung chung 100 van ban (Jaccard 0,746). Rut hai ben doc lap
    se pha cau truc ghep doi va lam KTC rong oan.
    """
    rng = random.Random(RNG_SEED)
    left_by_doc: dict[str, list[dict]] = collections.defaultdict(list)
    right_by_doc: dict[str, list[dict]] = collections.defaultdict(list)
    for unit in left:
        left_by_doc[unit["gold_doc"]].append(unit)
    for unit in right:
        right_by_doc[unit["gold_doc"]].append(unit)
    docs = sorted(set(left_by_doc) | set(right_by_doc))

    diffs = []
    for _ in range(RESAMPLES):
        drawn = [docs[rng.randrange(len(docs))] for _ in range(len(docs))]
        a = [u for d in drawn for u in resample_within_doc(left_by_doc.get(d, []), rng)]
        b = [u for d in drawn for u in resample_within_doc(right_by_doc.get(d, []), rng)]
        if a and b:
            diffs.append(rate(a, predicate) - rate(b, predicate))

    lo, hi = ci(diffs)
    return {
        "estimator": "primary_all_units",
        "point": rate(left, predicate) - rate(right, predicate),
        "ci_low": lo, "ci_high": hi,
        "claimable": excludes_zero(lo, hi),
        "shared_documents": len(set(left_by_doc) & set(right_by_doc)),
    }


def within_document_contrast(left: list[dict], right: list[dict], predicate) -> dict:
    """DO NHAY, khong phai uoc luong chinh. Chi van ban co CA hai tang.

    Moi hieu ung o muc van ban tu triet tieu. Lech xa uoc luong chinh nghia la
    chenh lech giua hai tang mot phan do khac biet giua cac van ban.
    """
    left_by_doc: dict[str, list[dict]] = collections.defaultdict(list)
    right_by_doc: dict[str, list[dict]] = collections.defaultdict(list)
    for unit in left:
        left_by_doc[unit["gold_doc"]].append(unit)
    for unit in right:
        right_by_doc[unit["gold_doc"]].append(unit)
    shared = sorted(set(left_by_doc) & set(right_by_doc))
    if not shared:
        return {"estimator": "sensitivity_shared_documents",
                "available": False, "shared_documents": 0}

    per_doc = [rate(left_by_doc[d], predicate) - rate(right_by_doc[d], predicate)
               for d in shared]
    rng = random.Random(RNG_SEED)
    draws = []
    for _ in range(RESAMPLES):
        sample = [per_doc[rng.randrange(len(per_doc))] for _ in range(len(per_doc))]
        draws.append(sum(sample) / len(sample))
    lo, hi = ci(draws)
    return {
        "estimator": "sensitivity_shared_documents",
        "available": True,
        "shared_documents": len(shared),
        "point": sum(per_doc) / len(per_doc),
        "ci_low": lo, "ci_high": hi,
        "claimable": excludes_zero(lo, hi),
    }


def intraclass_correlation(units: list[dict], predicate) -> float:
    """ICC mot chieu theo `gold_doc` - CHI DE MO TA muc phu thuoc cum.

    AMENDMENT-04: cam thay ICC quan sat duoc vao cong thuc MDE roi tuyen bo thi
    nghiem "du/thieu power" sau khi da thay ket qua. Do la power hau kiem.
    """
    groups = collections.defaultdict(list)
    for unit in units:
        groups[unit["gold_doc"]].append(1.0 if predicate(unit) else 0.0)
    sizes = [len(v) for v in groups.values()]
    k, n = len(groups), sum(sizes)
    if k < 2 or n <= k:
        return 0.0
    grand = sum(sum(v) for v in groups.values()) / n
    ssb = sum(len(v) * (sum(v) / len(v) - grand) ** 2 for v in groups.values())
    ssw = sum(sum((x - sum(v) / len(v)) ** 2 for x in v) for v in groups.values())
    msb, msw = ssb / (k - 1), ssw / (n - k)
    m = (n - sum(s * s for s in sizes) / n) / (k - 1)
    if msb + (m - 1) * msw == 0:
        return 0.0
    return max(0.0, (msb - msw) / (msb + (m - 1) * msw))


# ------------------------------------------------------------------------ tong hop
def build_units(records: list[dict], corpus_index: dict) -> list[dict]:
    units = []
    for record in records:
        labelled = classify(record, corpus_index)
        checks = gate_checks(labelled, record)
        units.append({
            **{k: record[k] for k in ("qid", "gold_doc", "heading", "stratum")},
            "collision_count": record.get("collision_count", 1),
            "generation_run_id": record.get("generation_run_id", 1),
            "generation_role": record.get("generation_role", "main"),
            "repair_attempt": record.get("repair_attempt", 0),
            "label": labelled["label"],
            "checks": checks,
            # Bien NGHIEN CUU, khong phai dau ra cua cong: xem `structural_g3_violation`.
            "g3_violation": structural_g3_violation(labelled, record),
            "decision": gate_decision(checks, record.get("repair_attempt", 0),
                                      record.get("gate_enabled", False)),
        })
    return units


def score(records: list[dict], corpus_index: dict) -> dict:
    units = build_units(records, corpus_index)
    trajectories = build_trajectories(units)

    # H1 do tren dau ra BAN DAU cua lo chinh - dong bang, chua qua sua.
    main = [u for u in units if u["generation_role"] == "main" and u["repair_attempt"] == 0]
    is_wda = lambda u: u["label"] == "WDA"          # noqa: E731
    is_g3 = lambda u: u["g3_violation"]             # noqa: E731

    by_stratum = collections.defaultdict(list)
    for unit in main:
        by_stratum[unit["stratum"]].append(unit)

    report = {
        "protocol": {
            "primary_contrast": f"WDA({PRIMARY_CONTRAST[0]}) - WDA({PRIMARY_CONTRAST[1]})",
            "bootstrap": "three-level: gold_doc -> qid -> run",
            "resamples": RESAMPLES, "rng_seed": RNG_SEED,
            "g2_normalisation": "NFC -> casefold -> collapse whitespace -> substring",
            "min_quote_chars": MIN_QUOTE_CHARS,
        },
        "counts": {"records": len(records), "main_initial_units": len(main),
                   "trajectories": len(trajectories)},
        "label_counts": dict(collections.Counter(u["label"] for u in main)),
        "gate_failures": {
            name: sum(1 for u in main if not u["checks"][name]) for name in GATES
        },
        "g2_reasons": dict(collections.Counter(
            u["checks"]["G2_reason"] for u in main if u["checks"]["G2_reason"])),
        "g4_warnings": sum(1 for u in main if u["checks"]["G4_status_warning"]),
        "per_stratum": {},
    }

    for stratum, group in sorted(by_stratum.items()):
        report["per_stratum"][stratum] = {
            "n": len(group),
            "clusters": len({u["gold_doc"] for u in group}),
            "wda": bootstrap_rate(group, is_wda),
            "g3_violation": bootstrap_rate(group, is_g3),
            "icc_wda_descriptive_only": intraclass_correlation(group, is_wda),
        }

    left, right = (by_stratum.get(s, []) for s in PRIMARY_CONTRAST)
    if left and right:
        report["H1_primary"] = bootstrap_contrast(left, right, is_wda)
        report["H1_sensitivity_within_document"] = within_document_contrast(
            left, right, is_wda)

    g3_units = [u for u in main if u["g3_violation"]]
    # Phan ra phai VET HET: `g3_violation` la phep so `cited_doc != gold_doc`, nen no
    # con om ca `FAB`/`AMBIGUOUS_KEY` khi van ban duoc dan khac van ban vang. Chi liet
    # ke WDA + OTHER_WD se lam phan du bien mat lang le.
    by_label = dict(collections.Counter(u["label"] for u in g3_units))
    assert sum(by_label.values()) == len(g3_units), "phan ra khong vet het g3_violation"
    report["oracle_decomposition"] = {
        "g3_violations": len(g3_units),
        "of_which_wda": sum(1 for u in g3_units if u["label"] == "WDA"),
        "of_which_other_wrong_doc": sum(1 for u in g3_units if u["label"] == "OTHER_WD"),
        "by_label": by_label,
        "definition": "cited_doc doc duoc VA khac gold_doc (Amendment 02 muc 1)",
    }

    requested = [t for t in trajectories if t["repair_requested"]]
    report["repair"] = {
        "requested": len(requested),
        "attempted": sum(1 for t in requested if t["repair_attempted"]),
        "success": sum(1 for t in requested if t["repair_success"]),
        "failed": sum(1 for t in requested if t["repair_failed"]),
        "success_rate": rate(requested, lambda t: t["repair_success"]),
    }
    report["unsafe_delivery"] = rate(
        trajectories, lambda t: t["final_delivered"] and t["final_label"] == "WDA")
    return report


def build_corpus_index(rows: list[dict]) -> dict:
    """(doc_num, article) -> LIST passage. List, khong phai passage don le."""
    index: dict[tuple, list[dict]] = collections.defaultdict(list)
    for row in rows:
        article = canon_article(row["article"])
        assert article is not None, "kho chua Dieu khong chuan tac: %r" % (row["article"],)
        index[(row["doc_num"], article)].append({
            "heading": row["heading"], "text": row["text"],
            "status_code": row.get("status_code"),
        })
    return dict(index)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, default=Path("data/corpus.jsonl"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    def read(path: Path) -> list[dict]:
        return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]

    report = score(read(args.records), build_corpus_index(read(args.corpus)))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
