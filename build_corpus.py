# -*- coding: utf-8 -*-
"""
Dung kho ngu lieu + bo cau hoi cho thi nghiem D1 (deceptive grounding, luat VN).

Chay:
    python build_corpus.py              # dung data/corpus.jsonl + data/questions.jsonl
    python build_corpus.py --selfcheck  # kiem tinh dung, khong ghi file, khong ton tien

KHONG goi LLM. KHONG can nhan tay. Toan bo dap an lay tu chinh cau truc van ban:
tieu de Dieu -> cau hoi, so hieu van ban + so Dieu -> dap an vang.
"""
import argparse, collections, json, os, random, re, sqlite3, sys, unicodedata
from pathlib import Path

os.environ.setdefault("HF_HOME", r"E:\ai-cache\huggingface")

# Ghim revision -> tai lai bao gio cung ra dung bo du lieu nay.
REPO = "undertheseanlp/UTS_VLC"
REVISION = "decbf8d7c0e1f18bdf1d4dcb429ff0fc322d4231"
SPLIT = "data/2026-00000-of-00001.parquet"
META = "database/vn_law.sqlite"

SEED = 20260822          # co dinh truoc khi chay trial dau tien
N_PER_STRATUM = 100      # 3 tang x 100 = 300 cau hoi
MIN_HEAD = 8             # tieu de Dieu ngan hon -> bo (vd "Ap dung")
MIN_BODY = 200           # than Dieu ngan hon -> bo (dieu khoan rong)
JACCARD_NEAR = 0.60      # nguong "gan giong" giua hai tieu de

OUT = Path(__file__).parent / "data"
ART = re.compile(r"^#{0,6}\s*\*{0,2}Điều\s+(\d+)[\.\:]?\s*\*{0,2}\s*(.*)$", re.M)


def norm(s: str) -> str:
    """Chuan hoa tieu de de so khop: NFC, ha chu, bo dau cau, gop khoang trang."""
    s = unicodedata.normalize("NFC", (s or "").lower())
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def load_source():
    from huggingface_hub import hf_hub_download
    import pyarrow.parquet as pq
    pqf = hf_hub_download(REPO, SPLIT, repo_type="dataset", revision=REVISION)
    dbf = hf_hub_download(REPO, META, repo_type="dataset", revision=REVISION)
    docs = pq.read_table(pqf).to_pylist()
    con = sqlite3.connect(dbf)
    status = {dn: (sc, ef, et) for dn, sc, ef, et in
              con.execute("select doc_num, status_code, eff_from, eff_to from laws")}
    return docs, status


def split_articles(docs, status):
    """Cat moi van ban thanh cac Dieu. Tra ve list passage phang."""
    out = []
    for d in docs:
        content = d["content"] or ""
        ms = list(ART.finditer(content))
        for i, m in enumerate(ms):
            end = ms[i + 1].start() if i + 1 < len(ms) else len(content)
            body = content[m.start():end].strip()
            head = norm(m.group(2))
            if len(head) < MIN_HEAD or len(body) < MIN_BODY:
                continue
            sc, ef, et = status.get(d["id"], (None, None, None))
            out.append({
                "doc_num": d["id"],
                "doc_title": d["title"],
                "doc_type": d["type"],
                "status_code": sc,        # CHL=con hieu luc, HHL1P=het mot phan, CCHL=chua hieu luc
                "eff_from": ef,
                "eff_to": et,
                "article": int(m.group(1)),
                "heading": head,
                "heading_raw": m.group(2).strip(),
                "text": body,
            })
    return out


def stratify(passages):
    """
    Chia cau hoi ung vien thanh 3 tang do kho, dua tren va cham tieu de.
    Tang cang cao thi bay deceptive grounding cang manh.

    Luu y ve du lieu that: (so hieu, so Dieu) KHONG duy nhat -- mot so van ban lap
    lai so Dieu (phu luc, hoac luat sua doi trich nguyen van Dieu cua luat khac).
    Nhung passage do van nam trong kho de truy hoi, nhung KHONG duoc lam dap an vang,
    vi mot trich dan (so hieu + Dieu) se tro vao >1 doan -> khong cham diem duoc.
    """
    dup = {k for k, n in collections.Counter(
        (p["doc_num"], p["article"]) for p in passages).items() if n > 1}
    usable = [p for p in passages if (p["doc_num"], p["article"]) not in dup]
    print("khoa trung  : %d khoa (so hieu, Dieu) tro vao >1 doan -> loai khoi dap an vang" % len(dup))
    print("dung lam dap an: %d/%d passage" % (len(usable), len(passages)))

    by_head = collections.defaultdict(list)
    for p in usable:
        by_head[p["heading"]].append(p)

    tokens = {h: set(h.split()) for h in by_head}
    heads = list(by_head)

    def has_near(h, own_doc):
        """Co tieu de gan giong o van ban KHAC khong?"""
        a = tokens[h]
        for g in heads:
            if g == h:
                continue
            b = tokens[g]
            if len(a & b) / max(1, len(a | b)) >= JACCARD_NEAR:
                if any(p["doc_num"] != own_doc for p in by_head[g]):
                    return True
        return False

    strata = {"exact": [], "near": [], "none": []}
    for h, ps in by_head.items():
        docs_with = {p["doc_num"] for p in ps}
        if len(docs_with) > 1:
            # Tieu de y het nhau o >=2 van ban: moi the hien la mot cau hoi,
            # va cac the hien con lai la moi nhu deceptive grounding co san.
            for p in ps:
                strata["exact"].append((p, sorted(docs_with - {p["doc_num"]})))
        else:
            p = ps[0]
            if p["status_code"] != "CHL":
                continue          # tang near/none chi lay van ban con hieu luc
            (strata["near"] if has_near(h, p["doc_num"]) else strata["none"]).append((p, []))
    return strata


def build_questions(strata, n_per):
    rnd = random.Random(SEED)
    qs = []
    for name in ("exact", "near", "none"):
        pool = strata[name]
        pool.sort(key=lambda x: (x[0]["doc_num"], x[0]["article"]))   # tat dinh truoc khi bot
        pick = pool if len(pool) <= n_per else rnd.sample(pool, n_per)
        for p, distractors in pick:
            qs.append({
                "qid": "%s-%s-%d" % (name, p["doc_num"].replace("/", "_"), p["article"]),
                "stratum": name,
                "question": "Trong %s (số %s), quy định về \"%s\" nằm ở Điều nào và nội dung ra sao?"
                            % (p["doc_title"], p["doc_num"], p["heading_raw"]),
                "gold_doc": p["doc_num"],
                "gold_article": p["article"],
                "gold_status": p["status_code"],
                "heading": p["heading"],
                "collision_docs": distractors,   # van ban khac co Dieu trung TIEU DE y het
            })
    qs.sort(key=lambda q: q["qid"])
    return qs


def selfcheck(passages, strata, questions):
    """Mot phep kiem chay duoc: sai o dau thi vo o day, truoc khi tieu mot xu nao."""
    assert passages, "khong cat duoc Dieu nao"
    assert all(p["article"] > 0 for p in passages)
    assert all(len(p["text"]) >= MIN_BODY for p in passages)

    # Moi cau hoi phai tro ve dung mot passage co that.
    index = {(p["doc_num"], p["article"]): p for p in passages}
    for q in questions:
        key = (q["gold_doc"], q["gold_article"])
        assert key in index, "dap an vang tro vao passage khong ton tai: %s" % (key,)
        assert index[key]["heading"] == q["heading"]

    # Tang "exact" phai co moi nhu that; tang "none" phai khong co.
    ex = [q for q in questions if q["stratum"] == "exact"]
    no = [q for q in questions if q["stratum"] == "none"]
    assert ex and all(q["collision_docs"] for q in ex), "tang exact phai co van ban va cham"
    assert no and not any(q["collision_docs"] for q in no), "tang none khong duoc co va cham"

    # Tang near/none chi duoc lay van ban con hieu luc.
    for q in questions:
        if q["stratum"] in ("near", "none"):
            assert q["gold_status"] == "CHL", "tang %s lot van ban %s" % (q["stratum"], q["gold_status"])

    # qid phai duy nhat -> khong cham diem trung.
    assert len({q["qid"] for q in questions}) == len(questions), "qid trung"
    print("selfcheck OK: %d passage, %d cau hoi" % (len(passages), len(questions)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selfcheck", action="store_true", help="kiem tra roi thoat, khong ghi file")
    args = ap.parse_args()

    docs, status = load_source()
    passages = split_articles(docs, status)
    strata = stratify(passages)
    questions = build_questions(strata, N_PER_STRATUM)

    print("nguon      : %s @ %s" % (REPO, REVISION[:12]))
    print("van ban    : %d" % len(docs))
    print("passage    : %d Dieu (sau loc heading>=%d, body>=%d)" % (len(passages), MIN_HEAD, MIN_BODY))
    cnt = collections.Counter(p["status_code"] for p in passages)
    print("hieu luc   : %s" % dict(cnt))
    for k in ("exact", "near", "none"):
        print("tang %-6s: %d ung vien" % (k, len(strata[k])))
    print("cau hoi    : %d (seed=%d)" % (len(questions), SEED))

    selfcheck(passages, strata, questions)
    if args.selfcheck:
        return

    OUT.mkdir(exist_ok=True)
    with open(OUT / "corpus.jsonl", "w", encoding="utf-8") as f:
        for p in passages:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    with open(OUT / "questions.jsonl", "w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    print("da ghi %s va %s" % (OUT / "corpus.jsonl", OUT / "questions.jsonl"))


if __name__ == "__main__":
    sys.exit(main())
