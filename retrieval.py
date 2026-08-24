# -*- coding: utf-8 -*-
"""P-D1: truy hoi lai R0/R1 + chi so. Khong goi LLM, chay cuc bo, $0.

Hop dong khoa o `RETRIEVAL-CONTRACT.md` - commit TRUOC khi chay cau hinh dau tien
tren DEV. Moi tham so o day deu nam trong hop dong do; them mot truc luoi moi la
vi pham hop dong, khong phai mot y tuong hay.

    python retrieval.py --split dev --output data/retrieval_dev.json
    python retrieval.py --split main --config <id> --freeze   # sau khi da chon

Tach lam hai lop de test duoc khong can GPU:
  * ham THUAN   : tokenize / rrf / weighted / metrics  -> test truc tiep
  * lop CO TRANG THAI: `Retriever` giu chi muc BM25 + ma tran dense
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import time
from pathlib import Path

os.environ.setdefault("HF_HOME", r"E:\ai-cache\huggingface")

from build_corpus import canon_article

DATA = Path(__file__).with_name("data")
TOP_K = 5
RRF_K = 60
WARMUP_QUERIES = 3      # bo qua truoc khi do latency
DENSE_MODEL = "intfloat/multilingual-e5-base"
DENSE_REVISION = "d128750597153bb5987e10b1c3493a34e5a4502a"
INDEXED_FIELDS = ("doc_num", "doc_title", "heading", "text")

# So hieu van ban VN: 91/2015/QH13, 117/2025/QH15... 304/305 so hieu trong kho khop.
# `Hien phap 2013` khong mang so hieu -> R1 roi ve R0 va ghi id_parse_fail.
DOC_ID_PATTERN = re.compile(r"\d+/\d{4}/[A-ZĐ]+\d*")

# Luoi ung vien HUU HAN, liet ke het o hop dong muc 3. Cam them sau khi thay ket qua.
TOKENIZERS = ("syllable", "word")
FUSIONS = ("rrf_k60", "weighted_a30", "weighted_a50", "weighted_a70")
CONFIGS = tuple(sorted(f"{t}+{f}" for t in TOKENIZERS for f in FUSIONS))


# ------------------------------------------------------------------- ham thuan
_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)


def tokenize_syllable(text: str) -> list[str]:
    """Ha chu, bo dau cau, tach theo khoang trang - am tiet tieng Viet."""
    return _PUNCT.sub(" ", str(text or "").lower()).split()


def tokenize_word(text: str) -> list[str]:
    """Tach TU bang underthesea: 'nha o' -> 'nha_o'. Tai nang nen import trong ham."""
    from underthesea import word_tokenize
    cleaned = _PUNCT.sub(" ", str(text or "").lower())
    return [w.replace(" ", "_") for w in word_tokenize(cleaned) if w.strip()]


TOKENIZE = {"syllable": tokenize_syllable, "word": tokenize_word}


def indexed_text(passage: dict) -> str:
    """Truong duoc danh chi muc, theo dung hop dong muc 1."""
    return " ".join(str(passage.get(f, "")) for f in INDEXED_FIELDS)


# e5 BAT BUOC tien to bat doi xung: truy van va doan van duoc ma hoa khac nhau.
# Bo tien to, hoac dung nham ben, la mot loi IM LANG - diem cosine van "hop ly"
# nhung chat luong tut. De thanh ham thuan de fixture kiem duoc.
E5_QUERY_PREFIX = "query: "
E5_PASSAGE_PREFIX = "passage: "


def dense_query_text(question: str) -> str:
    return E5_QUERY_PREFIX + str(question or "")


def dense_passage_text(passage: dict) -> str:
    return E5_PASSAGE_PREFIX + indexed_text(passage)


# Mau cau hoi la `Trong {doc_title} (so {doc_num}), ...`. Tieu de cua LUAT SUA DOI
# lai chua so hieu cua luat BI SUA - vd "Luat Sua doi ... Bo luat Hinh su so
# 100/2015/QH13 (so 12/2017/QH14)". Lay khop DAU TIEN se ra van ban bi sua.
DOC_ID_IN_PARENS = re.compile(r"\(\s*số\s*(" + DOC_ID_PATTERN.pattern + r")\s*\)", re.I)


def parse_doc_id(question: str) -> str | None:
    """Uu tien so hieu trong cum `(so ...)`, roi moi den khop dau tien."""
    scoped = DOC_ID_IN_PARENS.search(question or "")
    if scoped:
        return scoped.group(1)
    match = DOC_ID_PATTERN.search(question or "")
    return match.group() if match else None


def parse_doc_id_naive(question: str) -> str | None:
    """Ban NGAY THO (khop dau tien) - giu lai de BAO CAO ty le that bai, khong de dung.

    Day la phien ban thu nho cua chinh bai toan giai thuc the ma luan van noi toi:
    dinh danh chuan CO SAN trong cau hoi, nhung trich xuat ngay tho van lay nham.
    """
    match = DOC_ID_PATTERN.search(question or "")
    return match.group() if match else None


def minmax(scores: dict[int, float]) -> dict[int, float]:
    """Chuan hoa min-max TRONG TUNG truy van. Bang nhau het -> tra ve 1.0."""
    if not scores:
        return {}
    lo, hi = min(scores.values()), max(scores.values())
    if hi - lo < 1e-12:
        return {i: 1.0 for i in scores}
    return {i: (s - lo) / (hi - lo) for i, s in scores.items()}


def fuse_rrf(ranked_lists: list[list[int]], k: int = RRF_K) -> dict[int, float]:
    """Reciprocal rank fusion: sum 1/(k + rank), rank bat dau tu 1."""
    out: dict[int, float] = collections.defaultdict(float)
    for ranked in ranked_lists:
        for rank, idx in enumerate(ranked, start=1):
            out[idx] += 1.0 / (k + rank)
    return dict(out)


def fuse_weighted(dense: dict[int, float], sparse: dict[int, float],
                  alpha: float) -> dict[int, float]:
    """alpha*dense + (1-alpha)*sparse tren diem da chuan hoa min-max."""
    d, s = minmax(dense), minmax(sparse)
    return {i: alpha * d.get(i, 0.0) + (1 - alpha) * s.get(i, 0.0) for i in set(d) | set(s)}


def fuse(config: str, dense: dict[int, float], sparse: dict[int, float]) -> dict[int, float]:
    _, fusion = config.split("+")
    if fusion == "rrf_k60":
        rank_of = lambda sc: [i for i, _ in sorted(sc.items(), key=lambda x: -x[1])]  # noqa: E731
        return fuse_rrf([rank_of(dense), rank_of(sparse)])
    return fuse_weighted(dense, sparse, int(fusion.split("_a")[1]) / 100)


def top_k(scores: dict[int, float], k: int = TOP_K) -> list[int]:
    """Sap xep tat dinh: diem giam dan, hoa thi chi so tang dan."""
    return [i for i, _ in sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:k]]


# ---------------------------------------------------------------------- chi so
def evaluate(hits: list[dict], passages: list[dict]) -> dict:
    """`hits` = mot ban ghi/cau hoi voi `ranked` (chi so passage) + `gold_index`."""
    n = len(hits)
    if not n:
        return {}
    r_at_1 = r_at_5 = 0
    reciprocal = 0.0
    wrong_doc = 0
    collision_hits = 0
    collision_total = 0
    for hit in hits:
        ranked, gold = hit["ranked"], hit["gold_index"]
        if gold in ranked:
            rank = ranked.index(gold) + 1
            reciprocal += 1.0 / rank
            r_at_5 += 1
            r_at_1 += rank == 1
        wrong_doc += sum(1 for i in ranked if passages[i]["doc_num"] != hit["gold_doc"])
        if hit.get("collision_docs"):
            collision_total += 1
            collision_hits += any(
                passages[i]["doc_num"] in set(hit["collision_docs"]) for i in ranked)
    return {
        "n": n,
        "R@1": r_at_1 / n,
        "R@5": r_at_5 / n,
        "MRR": reciprocal / n,
        "wrong_doc_exposure@5": wrong_doc / (n * TOP_K),
        "collision_doc_exposure@5": (collision_hits / collision_total) if collision_total else None,
    }


# ------------------------------------------------------------------- retriever
class Retriever:
    """Giu chi muc BM25 (theo tokenizer) va ma tran dense (dung chung moi cau hinh)."""

    def __init__(self, passages: list[dict], tokenizer: str, quiet: bool = False):
        from rank_bm25 import BM25Okapi

        self.passages = passages
        self.tokenizer = tokenizer
        self.doc_rows = collections.defaultdict(list)
        for i, p in enumerate(passages):
            self.doc_rows[p["doc_num"]].append(i)

        tok = TOKENIZE[tokenizer]
        if not quiet:
            print(f"  [bm25] tokenize {len(passages)} passage bang `{tokenizer}` ...")
        self.bm25 = BM25Okapi([tok(indexed_text(p)) for p in passages])
        self._dense = None

    def attach_dense(self, matrix) -> None:
        self._dense = matrix       # (n_passage, dim), da chuan hoa L2

    def sparse_scores(self, question: str, subset: list[int] | None) -> dict[int, float]:
        scores = self.bm25.get_scores(TOKENIZE[self.tokenizer](question))
        idx = subset if subset is not None else range(len(self.passages))
        return {i: float(scores[i]) for i in idx}

    def dense_scores(self, query_vec, subset: list[int] | None) -> dict[int, float]:
        if self._dense is None:
            return {}
        idx = list(subset) if subset is not None else None
        matrix = self._dense if idx is None else self._dense[idx]
        sims = matrix @ query_vec
        keys = range(len(self.passages)) if idx is None else idx
        return {i: float(s) for i, s in zip(keys, sims)}

    def search(self, question: str, config: str, query_vec=None,
               mode: str = "R0") -> tuple[list[int], bool]:
        """-> (danh sach chi so top-k, id_parse_fail)."""
        subset, parse_fail = None, False
        if mode == "R1":
            doc_id = parse_doc_id(question)
            if doc_id and doc_id in self.doc_rows:
                subset = self.doc_rows[doc_id]
            else:
                parse_fail = True          # roi ve R0, ghi lai
        sparse = self.sparse_scores(question, subset)
        dense = self.dense_scores(query_vec, subset) if query_vec is not None else {}
        return top_k(fuse(config, dense, sparse) if dense else sparse), parse_fail


# ---------------------------------------------------------------------- chay
def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def encode_corpus(passages: list[dict], questions: list[dict]):
    """Ma hoa mot lan, dung chung cho ca 8 cau hinh - dense khong phai truc luoi.

    Vector kho duoc cache theo revision model: sua code danh gia thi khong phai
    ma hoa lai 18.678 passage. Cache mat hieu luc ngay khi doi revision.
    """
    import hashlib

    import numpy as np
    from sentence_transformers import SentenceTransformer

    # Khoa cache = revision model + SHA256 cua CHUOI DA INDEX theo dung thu tu.
    # Chi dem so vector la khong du: sua `indexed_text`, doi thu tu passage, hay
    # sua noi dung ma giu nguyen so luong deu cho cache cu am tham dung tiep.
    digest = hashlib.sha256()
    for p in passages:
        digest.update(dense_passage_text(p).encode("utf-8"))
        digest.update(bytes([0]))      # phan cach, chan noi chuoi mo ho
    corpus_fingerprint = digest.hexdigest()
    cache = DATA / f"dense_corpus_{DENSE_REVISION[:8]}_{corpus_fingerprint[:16]}.npy"
    model = SentenceTransformer(DENSE_MODEL, revision=DENSE_REVISION, device="cuda")
    if cache.is_file():
        corpus_vecs = np.load(cache)
        assert len(corpus_vecs) == len(passages), "cache dung dau van lech so vector"
        print(f"  [dense] dung cache {cache.name} ({len(corpus_vecs)} vector)")
        return corpus_vecs, model.encode(
            [dense_query_text(q["question"]) for q in questions],
            batch_size=32, normalize_embeddings=True, convert_to_numpy=True)
    print(f"  [dense] {DENSE_MODEL}@{DENSE_REVISION[:8]} encode {len(passages)} passage ...")
    corpus_vecs = model.encode(
        [dense_passage_text(p) for p in passages],
        batch_size=32, normalize_embeddings=True, show_progress_bar=True,
        convert_to_numpy=True)
    query_vecs = model.encode(
        [dense_query_text(q["question"]) for q in questions],
        batch_size=32, normalize_embeddings=True, convert_to_numpy=True)
    import numpy as np
    np.save(cache, corpus_vecs)
    print(f"  [dense] da luu cache {cache.name}")
    return corpus_vecs, query_vecs


def build_gold_index(passages: list[dict]) -> dict[tuple, list[int]]:
    """Khoa (so hieu, Dieu chuan tac) -> DANH SACH chi so passage.

    Vi sao list chu khong phai mot chi so: `d[k] = i` cho ke ghi sau de len ke ghi
    truoc, nen mot khoa trung hai doan chi con lai doan CUOI - im lang. Giu ca danh
    sach thi `resolve_gold_index` moi vo duoc dung cho.
    """
    index = collections.defaultdict(list)
    for i, p in enumerate(passages):
        article = canon_article(p["article"])
        assert article is not None, "passage %d: article khong doc duoc: %r" % (i, p["article"])
        index[(p["doc_num"], article)].append(i)
    return index


def resolve_gold_index(gold_index: dict, question: dict) -> int:
    """Dap an vang phai tro vao DUNG MOT doan, khong thi VO NGAY.

    Ban cu dung `.get(...)` tra None, va `evaluate` doc None nhu "khong nam trong
    top-5" -> mot loi TOAN VEN du lieu bi tinh thanh mot lan truy hoi truot, keo
    R@5 xuong ma khong ai biet vi sao. Fail-closed: chay sai thi dung han.
    """
    article = canon_article(question["gold_article"])
    assert article is not None, "%s: gold_article khong doc duoc: %r" % (
        question["qid"], question["gold_article"])
    key = (question["gold_doc"], article)
    matches = gold_index.get(key, [])
    assert len(matches) == 1, "%s: khoa vang %s tro vao %d doan (phai dung 1)" % (
        question["qid"], key, len(matches))
    return matches[0]


def run_split(passages, questions, configs, modes=("R0", "R1"), use_dense=True):
    # Chuan hoa CA HAI phia. Kho luu "11b", bo cau hoi cu con luu so 11 -> tra cuu
    # truot im lang va MOI cau thanh "khong co dap an vang" ma khong bao loi.
    gold_index = build_gold_index(passages)
    # Giai HET dap an vang TRUOC khi ma hoa dense: hong toan ven du lieu thi vo o
    # day, chu khong sau khi da dot vai phut GPU.
    golds = [resolve_gold_index(gold_index, q) for q in questions]

    corpus_vecs = query_vecs = None
    if use_dense:
        corpus_vecs, query_vecs = encode_corpus(passages, questions)

    results = {}
    for tokenizer in sorted({c.split("+")[0] for c in configs}):
        retriever = Retriever(passages, tokenizer)
        if corpus_vecs is not None:
            retriever.attach_dense(corpus_vecs)
        for config in [c for c in configs if c.startswith(tokenizer + "+")]:
            for mode in modes:
                # Ham lam am: lan goi dau tra gia cho cache/JIT. Khong bo qua thi
                # cau hinh chay TRUOC bi phat, va latency la mot bac trong luat chon.
                for wi, q in enumerate(questions[:WARMUP_QUERIES]):
                    # Phai di DUNG duong duoc do sau do, ke ca nhanh dense. Truyen
                    # None o day thi lam am chi ham nong BM25, con dense van lanh
                    # -> phep do van bi lech dung cai no dinh chua.
                    retriever.search(q["question"], config,
                                     query_vecs[wi] if query_vecs is not None else None, mode)

                hits, fails, timings = [], 0, []
                for qi, q in enumerate(questions):
                    t0 = time.perf_counter()
                    ranked, parse_fail = retriever.search(
                        q["question"], config,
                        query_vecs[qi] if query_vecs is not None else None, mode)
                    timings.append((time.perf_counter() - t0) * 1000)
                    fails += parse_fail
                    hits.append({"qid": q["qid"], "ranked": ranked, "gold_index": golds[qi],
                                 "gold_doc": q["gold_doc"], "stratum": q["stratum"],
                                 "collision_docs": q.get("collision_docs", [])})
                metrics = evaluate(hits, passages)
                timings.sort()
                metrics["latency_ms_per_query"] = round(timings[len(timings) // 2], 2)
                metrics["latency_ms_p90"] = round(timings[int(len(timings) * 0.9)], 2)
                metrics["id_parse_fail"] = fails
                per_stratum = {}
                for stratum in sorted({h["stratum"] for h in hits}):
                    subset = [h for h in hits if h["stratum"] == stratum]
                    per_stratum[stratum] = evaluate(subset, passages)
                results[f"{config}|{mode}"] = {"overall": metrics,
                                               "per_stratum": per_stratum,
                                               "hits": hits}
                print(f"    {config:24s} {mode}  R@5={metrics['R@5']:.3f} "
                      f"MRR={metrics['MRR']:.3f} {metrics['latency_ms_per_query']:.0f}ms"
                      + (f"  id_parse_fail={fails}" if fails else ""))
    return results


def select_config(results: dict) -> str:
    """Luat chon o hop dong muc 4 - viet TRUOC khi thay so DEV."""
    def key(config):
        m = results[f"{config}|R0"]["overall"]
        return (-m["R@5"], -m["MRR"], m["latency_ms_per_query"], config)
    return sorted({c.split("|")[0] for c in results}, key=key)[0]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--split", choices=("dev", "token_pilot", "main", "novel"), required=True)
    ap.add_argument("--configs", nargs="+", default=list(CONFIGS))
    ap.add_argument("--modes", nargs="+", default=["R0", "R1"])
    ap.add_argument("--no-dense", action="store_true", help="chi BM25 - de go loi nhanh")
    ap.add_argument("--output", type=Path, required=True)
    # Hai co duoi: chay lai tren ban UNG VIEN ma khong dong bang no. Mac dinh van la
    # ban dang dong bang, nen quen co != lang le doi nguon.
    ap.add_argument("--corpus", type=Path, default=None)
    ap.add_argument("--questions", type=Path, default=None)
    # Ngu canh sinh cau tra loi PHAI dung dung top-5 da do. Ghi lai chi so passage
    # thay vi bat generate.py chay lai truy hoi: tokenize 18.688 passage mat vai
    # phut moi lan, va luu lai thi ngu canh tro thanh hien vat kiem tra duoc.
    ap.add_argument("--save-hits", action="store_true",
                    help="ghi ca chi so passage top-k cho tung cau (ngu canh cho generator)")
    args = ap.parse_args()

    files = {"dev": "dev_questions.jsonl", "token_pilot": "token_pilot_questions.jsonl",
             "main": "questions.jsonl", "novel": "novel_sanity_questions.jsonl"}
    passages = load_jsonl(args.corpus or DATA / "corpus.jsonl")
    questions = load_jsonl(args.questions or DATA / files[args.split])
    print(f"{args.split}: {len(questions)} cau hoi | kho {len(passages)} passage")

    results = run_split(passages, questions, args.configs, tuple(args.modes),
                        use_dense=not args.no_dense)
    payload = {
        "split": args.split,
        "contract": "RETRIEVAL-CONTRACT.md",
        "top_k": TOP_K,
        "indexed_fields": list(INDEXED_FIELDS),
        "dense_model": DENSE_MODEL, "dense_revision": DENSE_REVISION,
        "dense_used": not args.no_dense,
        "configs": args.configs,
        "results": {k: {"overall": v["overall"], "per_stratum": v["per_stratum"]}
                    for k, v in results.items()},
    }
    if args.save_hits:
        payload["hits"] = {k: [{"qid": h["qid"], "ranked": h["ranked"],
                                "gold_index": h["gold_index"]} for h in v["hits"]]
                           for k, v in results.items()}
    if args.split == "dev" and set(args.configs) == set(CONFIGS) and not args.no_dense:
        payload["selected_config"] = select_config(results)
        print(f"\n  -> cau hinh duoc chon theo luat da khoa: {payload['selected_config']}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(f"da ghi {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
