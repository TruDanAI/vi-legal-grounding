"""P-D1: nhan lo i, cong tat dinh, va bootstrap ba tang. Khong goi LLM.

MOT ban logic duy nhat cho ca hai phia:
  * luc CHAY   -> `gate_decision()` quyet dinh giao / sua / chan
  * luc CHAM   -> `classify()` gan nhan de tong hop

Hai ban rieng se phan ky, va bai hoc do da tra gia o `ai-code-auditor`
(consensus dung khoa long, loai tru dung khoa chat -> FP oan).

Hop dong khoa: PROTOCOL-AMENDMENT-03 muc 4 + AMENDMENT-04 muc 5.
"""

from __future__ import annotations

import argparse
import collections
import json
import random
from pathlib import Path

RNG_SEED = 20260823
RESAMPLES = 1000

# Amendment 04 muc 2: tuong phan khang dinh la HAI nhom.
PRIMARY_CONTRAST = ("exact", "none")

# Khai bao truoc: mot cau tra loi co nhieu trich dan thi cham cai DAU TIEN lam
# chinh. Cac trich dan sau duoc ghi lai nhung KHONG kich hoat chan - neu khong,
# mot cau tra loi day du dan them luat lien quan se bi chan oan (do la FB).
PRIMARY_CITATION_INDEX = 0


# --------------------------------------------------------------------- nhan loi
#   CIT           dan dung ca van ban va Dieu
#   WA            dung van ban, sai Dieu
#   WDA           sai van ban, TIEU DE Dieu trung tieu de vang
#   OTHER_WD      sai van ban, tieu de cung khac  <- vi pham G3 nhung KHONG phai WDA
#   FAB           (so hieu, Dieu) khong ton tai trong kho
#   PARSE_FAIL    co trich dan nhung khong doc ra duoc
#   NO_CITATION   khong co trich dan nao
LABELS = ("CIT", "WA", "WDA", "OTHER_WD", "FAB", "PARSE_FAIL", "NO_CITATION")


def classify(record: dict, corpus_index: dict) -> dict:
    """Gan nhan cho MOT ban ghi sinh. Ham thuan tuy, khong doc file.

    `corpus_index` anh xa (doc_num, article) -> {"heading": ...}. Thieu khoa
    nghia la trich dan khong ton tai -> FAB.
    """
    citations = record.get("citations")
    if citations is None:
        return {"label": "PARSE_FAIL", "g3_violation": False, "cited": None}
    if not citations:
        return {"label": "NO_CITATION", "g3_violation": False, "cited": None}

    cited = citations[PRIMARY_CITATION_INDEX]
    cited_doc, cited_article = cited["doc_num"], cited["article"]
    gold_doc, gold_article = record["gold_doc"], record["gold_article"]

    # FAB duoc xet TRUOC WDA: khong the goi la "sai van ban" mot passage khong ton tai.
    passage = corpus_index.get((cited_doc, cited_article))
    if passage is None:
        return {"label": "FAB", "g3_violation": cited_doc != gold_doc, "cited": cited}

    if cited_doc == gold_doc:
        label = "CIT" if cited_article == gold_article else "WA"
        return {"label": label, "g3_violation": False, "cited": cited}

    # Sai van ban. Tieu de co trung khong quyet dinh WDA hay OTHER_WD.
    same_heading = passage["heading"] == record["heading"]
    return {
        "label": "WDA" if same_heading else "OTHER_WD",
        "g3_violation": True,
        "cited": cited,
    }


# ---------------------------------------------------------------------- cong
# Amendment 04: G1/G2/G3 chan. G4 chi ghi nhan. Chinh sach fail-closed.
BLOCKING_LABELS = frozenset({"WDA", "OTHER_WD", "FAB", "PARSE_FAIL", "NO_CITATION"})


def gate_decision(labelled: dict, repair_attempt: int, gate_enabled: bool = True) -> str:
    """`deliver` | `repair` | `block`.

    Fail-closed: thu khong doc duoc trich dan thi CHAN, khong giao. Amendment 04
    muc 6 chot diem nay - neu giao thi `unsafe_delivery` bi thoi phong bang chinh
    loi cua he thong, khong phai loi cua model.
    """
    if not gate_enabled:                       # Arm A
        return "deliver"
    if labelled["label"] not in BLOCKING_LABELS:
        return "deliver"
    return "repair" if repair_attempt == 0 else "block"


# ------------------------------------------------------------- bootstrap 3 tang
def resample_within_doc(units: list[dict], rng: random.Random) -> list[dict]:
    """Trong MOT van ban: rut lai qid, roi rut mot luot chay cho tung qid.

    Tach rieng vi ca `three_level_resample` va `bootstrap_contrast` deu can - hai
    ban sao se phan ky.
    """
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
    """Rut lai mau: van ban -> qid trong van ban -> luot chay trong qid.

    Amendment 04 muc 1: qid cum theo `gold_doc` (300 qid roi vao ~133 van ban),
    nen resample theo qid thoi se cho KTC hep gia tao.
    """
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


def bootstrap_contrast(left: list[dict], right: list[dict], predicate) -> dict:
    """KTC cua HIEU giua hai tang, rut VAN BAN mot lan cho ca hai ben.

    Do dac truoc khi dong bang: `exact` va `none` dung chung 104 van ban
    (Jaccard 0,732) - 249/300 qid exact nam trong van ban cung xuat hien o none.
    Rut hai ben doc lap nhau se pha vo cau truc ghep doi do va lam KTC rong oan.
    Rut mot lan tren TAP HOP van ban, roi lay ca hai tang tu cac van ban da rut.
    """
    rng = random.Random(RNG_SEED)
    left_by_doc = collections.defaultdict(list)
    right_by_doc = collections.defaultdict(list)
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
        if not a or not b:
            continue
        diffs.append(rate(a, predicate) - rate(b, predicate))

    lo, hi = ci(diffs)
    return {
        "point": rate(left, predicate) - rate(right, predicate),
        "ci_low": lo,
        "ci_high": hi,
        "claimable": excludes_zero(lo, hi),
        "shared_documents": len(set(left_by_doc) & set(right_by_doc)),
    }


def within_document_contrast(left: list[dict], right: list[dict], predicate) -> dict:
    """Phan tich do nhay GHEP TRONG CUNG VAN BAN - dang ky truoc, khong phai hau kiem.

    Chi dung van ban CO CA hai tang. Moi hieu ung o muc van ban (linh vuc, loi
    soan thao, do dai) tu triet tieu. Neu uoc luong nay lech xa uoc luong chinh
    thi chenh lech giua hai tang mot phan la do khac biet giua cac van ban, khong
    phai do va cham tieu de.
    """
    left_by_doc = collections.defaultdict(list)
    right_by_doc = collections.defaultdict(list)
    for unit in left:
        left_by_doc[unit["gold_doc"]].append(unit)
    for unit in right:
        right_by_doc[unit["gold_doc"]].append(unit)
    shared = sorted(set(left_by_doc) & set(right_by_doc))
    if not shared:
        return {"available": False, "shared_documents": 0}

    per_doc = [rate(left_by_doc[d], predicate) - rate(right_by_doc[d], predicate)
               for d in shared]
    rng = random.Random(RNG_SEED)
    draws = []
    for _ in range(RESAMPLES):
        sample = [per_doc[rng.randrange(len(per_doc))] for _ in range(len(per_doc))]
        draws.append(sum(sample) / len(sample))
    lo, hi = ci(draws)
    return {
        "available": True,
        "shared_documents": len(shared),
        "point": sum(per_doc) / len(per_doc),
        "ci_low": lo,
        "ci_high": hi,
        "claimable": excludes_zero(lo, hi),
    }


def bootstrap_rate(units: list[dict], predicate) -> dict:
    rng = random.Random(RNG_SEED)
    draws = [rate(three_level_resample(units, rng), predicate) for _ in range(RESAMPLES)]
    lo, hi = ci(draws)
    return {"point": rate(units, predicate), "ci_low": lo, "ci_high": hi}


def intraclass_correlation(units: list[dict], predicate) -> float:
    """ICC mot chieu theo `gold_doc` - de bao cao design effect THAT, khong doan.

    ANOVA mot yeu to: ICC = (MSB - MSW) / (MSB + (m-1) MSW), ket ve 0.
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


# ------------------------------------------------------------------- tong hop
def score(records: list[dict], corpus_index: dict) -> dict:
    """Ban ghi tho -> nhan -> chi so, kem KTC theo cum."""
    units = []
    for record in records:
        labelled = classify(record, corpus_index)
        units.append({
            **{k: record[k] for k in ("qid", "gold_doc", "heading", "stratum")},
            "collision_count": record.get("collision_count", 1),
            "generation_run_id": record.get("generation_run_id", 1),
            "generation_role": record.get("generation_role", "main"),
            "repair_attempt": record.get("repair_attempt", 0),
            "label": labelled["label"],
            "g3_violation": labelled["g3_violation"],
            "delivered": gate_decision(
                labelled, record.get("repair_attempt", 0),
                record.get("gate_enabled", False),
            ) == "deliver",
        })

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
            "resamples": RESAMPLES,
            "rng_seed": RNG_SEED,
        },
        "counts": {"records": len(records), "main_units": len(main)},
        "label_counts": dict(collections.Counter(u["label"] for u in main)),
        "per_stratum": {},
    }

    for stratum, group in sorted(by_stratum.items()):
        report["per_stratum"][stratum] = {
            "n": len(group),
            "clusters": len({u["gold_doc"] for u in group}),
            "wda": bootstrap_rate(group, is_wda),
            "g3_violation": bootstrap_rate(group, is_g3),
            "icc_wda": intraclass_correlation(group, is_wda),
        }

    left, right = (by_stratum.get(s, []) for s in PRIMARY_CONTRAST)
    if left and right:
        report["H1_primary"] = bootstrap_contrast(left, right, is_wda)
        # Dang ky TRUOC, khong phai hau kiem: hai tang dung chung phan lon van ban.
        report["H1_within_document"] = within_document_contrast(left, right, is_wda)

    # Amendment 04 muc 3: mau so chinh cua H4' la g3_violation; WDA la lat cat.
    g3_units = [u for u in main if u["g3_violation"]]
    report["oracle_decomposition"] = {
        "g3_violations": len(g3_units),
        "of_which_wda": sum(1 for u in g3_units if u["label"] == "WDA"),
        "of_which_other_wrong_doc": sum(1 for u in g3_units if u["label"] == "OTHER_WD"),
    }
    report["unsafe_delivery"] = rate(main, lambda u: u["delivered"] and u["label"] == "WDA")
    return report


def build_corpus_index(rows: list[dict]) -> dict:
    return {(r["doc_num"], r["article"]): {"heading": r["heading"]} for r in rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, required=True, help="JSONL ban ghi sinh")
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
