# -*- coding: utf-8 -*-
"""Dung hai bo GIU RIENG, nam ngoai 900 cau khang dinh da dong bang.

    python build_splits.py --selfcheck     # kiem, khong ghi file
    python build_splits.py                 # ghi data/dev_questions.jsonl,
                                           #     data/token_pilot_questions.jsonl,
                                           #     data/splits_manifest.json

Vi sao phai co: 900 qid la TAP DANH GIA KHANG DINH. Chay R@5 tren no, thay thap,
roi chinh BM25 / embedding / fusion, roi chay lai = tinh chinh tren tap test. Moi
viec go loi va chon sieu tham so phai xay ra tren DEV.

    DEV          60 cau (20 moi tang) - duoc phep go loi, do R@5, chon cau hinh
    TOKEN-PILOT  20 cau (7/7/6)       - CHI doc usage_metadata, cam nhin chat luong

Khong goi LLM. Tat dinh theo seed. Hash ghi vao manifest TRUOC khi chay retrieval.
"""
import argparse
import collections
import hashlib
import json
import random
from pathlib import Path

from build_corpus import OUT, canon_article, pick_with_doc_cap, stratify

SPLIT_SEED = 20260824          # khac SEED cua bo chinh, co dinh truoc khi dung
DEV_PER_STRATUM = {"exact": 20, "near": 20, "none": 20}
PILOT_PER_STRATUM = {"exact": 7, "near": 7, "none": 6}
MAX_QID_PER_DOC_SPLIT = 1      # bo nho -> uu tien trai rong van ban toi da


def load_jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def keys_of(questions):
    # canon_article ca hai phia: bo cau hoi cu luu so, kho luu chuoi ("11b") -> neu
    # khong chuan hoa thi phep kiem "roi khoa" se DUNG GIA, vi 11 != "11".
    return {(q["gold_doc"], canon_article(q["gold_article"])) for q in questions}


def draw(strata, per_stratum, blocked_keys, rnd, tag):
    """Lay mau, bo qua moi khoa da bi dung o bo khac."""
    out = []
    for name, n in per_stratum.items():
        pool = [(p, extras) for p, extras in strata[name]
                if (p["doc_num"], p["article"]) not in blocked_keys]
        picked = pick_with_doc_cap(pool, n, MAX_QID_PER_DOC_SPLIT, rnd)
        assert len(picked) == n, "%s/%s chi lay duoc %d/%d" % (tag, name, len(picked), n)
        for p, extras in picked:
            out.append({
                "qid": "%s-%s-%s-%s" % (tag, name, p["doc_num"].replace("/", "_"), p["article"]),
                "split": tag,
                "stratum": name,
                "question": "Trong %s (số %s), quy định về \"%s\" nằm ở Điều nào và nội dung ra sao?"
                            % (p["doc_title"], p["doc_num"], p["heading_raw"]),
                "gold_doc": p["doc_num"],
                "gold_article": p["article"],
                "gold_status": p["status_code"],
                "heading": p["heading"],
                **extras,
            })
            blocked_keys.add((p["doc_num"], p["article"]))
    out.sort(key=lambda q: q["qid"])
    return out


def selfcheck(main_q, dev, pilot):
    """Sai o dau thi vo o day, truoc khi tieu mot xu nao."""
    main_keys, dev_keys, pilot_keys = keys_of(main_q), keys_of(dev), keys_of(pilot)

    assert len(dev) == sum(DEV_PER_STRATUM.values()), len(dev)
    assert len(pilot) == sum(PILOT_PER_STRATUM.values()), len(pilot)
    for name, n in DEV_PER_STRATUM.items():
        assert sum(1 for q in dev if q["stratum"] == name) == n, "DEV tang %s" % name
    for name, n in PILOT_PER_STRATUM.items():
        assert sum(1 for q in pilot if q["stratum"] == name) == n, "PILOT tang %s" % name

    # Khong chong khoa giua BA bo - day la dieu kien khien DEV thuc su giu rieng.
    assert not (dev_keys & main_keys), "DEV chong khoa voi main 900"
    assert not (pilot_keys & main_keys), "PILOT chong khoa voi main 900"
    assert not (pilot_keys & dev_keys), "PILOT chong khoa voi DEV"
    assert len(dev_keys) == len(dev) and len(pilot_keys) == len(pilot), "khoa trung trong bo"

    for q in dev + pilot:
        assert q["gold_status"] == "CHL", "%s lot van ban %s" % (q["qid"], q["gold_status"])
    # Tran ap THEO TANG, giong `build_questions`: mot van ban co the gop 1 cau o
    # `exact` va 1 cau o `near`. Kiem toan cuc se bao dong gia.
    for split_name, group in (("dev", dev), ("pilot", pilot)):
        for stratum in DEV_PER_STRATUM:
            per_doc = collections.Counter(
                q["gold_doc"] for q in group if q["stratum"] == stratum)
            if per_doc:
                assert max(per_doc.values()) <= MAX_QID_PER_DOC_SPLIT, (
                    "%s/%s vuot tran %d cau/van ban" % (split_name, stratum, MAX_QID_PER_DOC_SPLIT))
    print("selfcheck OK: DEV %d cau, PILOT %d cau, khong chong khoa" % (len(dev), len(pilot)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selfcheck", action="store_true")
    args = ap.parse_args()

    passages = load_jsonl(OUT / "corpus.jsonl")
    main_q = load_jsonl(OUT / "questions.jsonl")
    strata = stratify(passages)

    rnd = random.Random(SPLIT_SEED)
    blocked = keys_of(main_q)
    dev = draw(strata, DEV_PER_STRATUM, blocked, rnd, "dev")
    pilot = draw(strata, PILOT_PER_STRATUM, blocked, rnd, "pilot")

    main_docs = {q["gold_doc"] for q in main_q}
    shared_docs = len({q["gold_doc"] for q in dev} & main_docs)
    print("main 900   : %d cau, %d van ban" % (len(main_q), len(main_docs)))
    print("DEV        : %d cau, %d van ban (%d trung van ban voi main)"
          % (len(dev), len({q["gold_doc"] for q in dev}), shared_docs))
    print("PILOT      : %d cau, %d van ban" % (len(pilot), len({q["gold_doc"] for q in pilot})))

    selfcheck(main_q, dev, pilot)
    if args.selfcheck:
        return

    for name, rows in (("dev_questions.jsonl", dev), ("token_pilot_questions.jsonl", pilot)):
        with open(OUT / name, "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    manifest = {
        "split_seed": SPLIT_SEED,
        "max_qid_per_doc": MAX_QID_PER_DOC_SPLIT,
        "sets": {
            "main": {"n": len(main_q), "file": "questions.jsonl",
                     "sha256": sha256_file(OUT / "questions.jsonl")},
            "dev": {"n": len(dev), "per_stratum": DEV_PER_STRATUM,
                    "file": "dev_questions.jsonl",
                    "sha256": sha256_file(OUT / "dev_questions.jsonl")},
            "token_pilot": {"n": len(pilot), "per_stratum": PILOT_PER_STRATUM,
                            "file": "token_pilot_questions.jsonl",
                            "sha256": sha256_file(OUT / "token_pilot_questions.jsonl")},
        },
        "disjointness": "khoa (so hieu, Dieu) roi nhau hoan toan giua ca ba bo",
        "known_limitation_document_overlap": (
            "DEV dung chung VAN BAN voi main 900 (%d/%d van ban). Roi nhau o muc van ban "
            "la BAT KHA THI: 159 van ban chua dung chi con 26 passage CHL trong 9 van ban, "
            "khong du cho 60 cau DEV. Rui ro con lai la nho vi sieu tham so truy hoi la "
            "toan cuc, khong theo tung van ban, va dich (so hieu, Dieu) thi roi nhau."
        ) % (shared_docs, len({q["gold_doc"] for q in dev})),
        "usage": {
            "dev": "go loi retrieval, do R@5, chon tokenizer/embedding/fusion. "
                   "FREEZE cau hinh sau DEV.",
            "token_pilot": "CHI doc usage_metadata sau khi cau hinh retrieval da freeze. "
                           "Cam nhin noi dung cau tra loi de chinh prompt/model/hypothesis.",
            "main": "chay DUNG MOT LAN sau khi tat ca da freeze.",
        },
    }
    (OUT / "splits_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("da ghi dev_questions.jsonl, token_pilot_questions.jsonl, splits_manifest.json")


if __name__ == "__main__":
    raise SystemExit(main())
