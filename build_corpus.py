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
N_PER_STRATUM = 300      # Amendment 03: 3 tang x 300 = 900 cau hoi
MAX_QID_PER_DOC = 3      # Amendment 04: chan cum theo van ban (300 qid -> ~133 van ban)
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

    # Chi muc nguoc: chi so voi tieu de CO CHUNG token. Quet toan bo O(n^2) tren
    # ~15k tieu de mat hang phut; loc truoc theo token cho ra dung ket qua, nhanh hon.
    inverted = collections.defaultdict(list)
    for h in heads:
        for t in tokens[h]:
            inverted[t].append(h)

    def near_evidence(h, own_doc):
        """Tieu de gan giong nhat o van ban KHAC -> ghi lai BANG CHUNG, khong chi True/False.

        Amendment 01 muc D: `has_near` cu chi tra bool, nen vai thang sau khong ai
        giai thich duoc vi sao mot cau nam o tang `near` ma khong tinh lai tu dau.
        """
        a = tokens[h]
        shared = collections.Counter()
        for t in a:
            shared.update(inverted[t])
        best = None
        for g, n_shared in shared.items():
            if g == h:
                continue
            j = n_shared / (len(a) + len(tokens[g]) - n_shared)
            if j < JACCARD_NEAR:
                continue
            other = next((p["doc_num"] for p in by_head[g] if p["doc_num"] != own_doc), None)
            if other is None:
                continue
            if best is None or j > best["max_jaccard"]:
                best = {"nearest_heading": g, "nearest_doc": other, "max_jaccard": round(j, 4)}
        return best

    strata = {"exact": [], "near": [], "none": []}
    for h, ps in by_head.items():
        docs_with = {p["doc_num"] for p in ps}
        if len(docs_with) > 1:
            # Tieu de y het nhau o >=2 van ban: moi the hien la mot cau hoi,
            # va cac the hien con lai la moi nhu deceptive grounding co san.
            # Amendment 01 muc A1: tang `exact` cung PHAI loc CHL, khong thi
            # no lech ca ve hieu luc lan ve va cham -> H1 so hai bien cung luc.
            for p in ps:
                if p["status_code"] != "CHL":
                    continue
                strata["exact"].append((p, {
                    "collision_docs": sorted(docs_with - {p["doc_num"]}),
                    "collision_count": len(docs_with),
                }))
        else:
            p = ps[0]
            if p["status_code"] != "CHL":
                continue          # tang near/none chi lay van ban con hieu luc
            evidence = near_evidence(h, p["doc_num"])
            base = {"collision_docs": [], "collision_count": 1}
            if evidence:
                strata["near"].append((p, {**base, **evidence}))
            else:
                strata["none"].append((p, base))
    return strata


def pick_with_doc_cap(pool, n_per, cap, rnd):
    """Trai deu TIEU DE truoc, va khong van ban nao qua `cap` cau hoi.

    Amendment 04 muc 1: lay theo passage khong trang thi 300 qid don ve ~99 van ban
    (co van ban 36 cau) -> phuong sai bi danh gia thap. Lay 1 qid/tieu de lai lam
    cum van ban TE HON (64 van ban) vi tieu de va cham don ve vai luat lon. Tran
    theo van ban la thu duy nhat chan duoc ca hai.
    """
    order = sorted(pool, key=lambda x: (x[0]["doc_num"], x[0]["article"]))  # tat dinh
    rnd.shuffle(order)

    per_doc = collections.Counter()
    seen_heading, taken, picked = set(), set(), []
    for allow_repeat_heading in (False, True):     # vong 1 uu tien tieu de moi
        for p, extras in order:
            if len(picked) == n_per:
                return picked
            key = (p["doc_num"], p["article"])
            if key in taken or per_doc[p["doc_num"]] >= cap:
                continue
            if not allow_repeat_heading and p["heading"] in seen_heading:
                continue
            picked.append((p, extras))
            taken.add(key)
            seen_heading.add(p["heading"])
            per_doc[p["doc_num"]] += 1
    return picked


def build_questions(strata, n_per):
    rnd = random.Random(SEED)
    qs = []
    for name in ("exact", "near", "none"):
        for p, extras in pick_with_doc_cap(strata[name], n_per, MAX_QID_PER_DOC, rnd):
            qs.append({
                "qid": "%s-%s-%d" % (name, p["doc_num"].replace("/", "_"), p["article"]),
                "stratum": name,
                "question": "Trong %s (số %s), quy định về \"%s\" nằm ở Điều nào và nội dung ra sao?"
                            % (p["doc_title"], p["doc_num"], p["heading_raw"]),
                "gold_doc": p["doc_num"],
                "gold_article": p["article"],
                "gold_status": p["status_code"],
                "heading": p["heading"],
                **extras,        # collision_docs, collision_count, va bang chung `near`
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

    # Amendment 01 A1: CA BA tang chi duoc lay van ban con hieu luc. Truoc day chi
    # near/none bi rang buoc, nen `exact` lot 52/100 HHL1P -> H1 lech ca ve hieu luc.
    for q in questions:
        assert q["gold_status"] == "CHL", "tang %s lot van ban %s" % (q["stratum"], q["gold_status"])

    # Amendment 04: tran cum theo van ban, kiem tung tang mot.
    for name in ("exact", "near", "none"):
        group = [q for q in questions if q["stratum"] == name]
        # Cong khop la chua du: mot tang hut cau (pool can) van cho tong dung neu
        # tang khac bu vao. Kiem TUNG tang bang dung N_PER_STRATUM.
        assert len(group) == N_PER_STRATUM, (
            "tang %s co %d cau, phai dung %d" % (name, len(group), N_PER_STRATUM))
        per_doc = collections.Counter(q["gold_doc"] for q in group)
        assert per_doc, "tang %s rong" % name
        assert max(per_doc.values()) <= MAX_QID_PER_DOC, (
            "tang %s co van ban %d cau, vuot tran %d" % (name, max(per_doc.values()), MAX_QID_PER_DOC))

    # collision_count phai khop voi collision_docs, khong duoc lech.
    for q in questions:
        assert q["collision_count"] == len(q["collision_docs"]) + 1, (
            "collision_count lech o %s" % q["qid"])
    # Bang chung `near` phai co that - khong co thi vai thang sau khong giai thich duoc.
    for q in questions:
        if q["stratum"] == "near":
            assert q.get("max_jaccard", 0) >= JACCARD_NEAR, "tang near thieu bang chung: %s" % q["qid"]
            assert q["nearest_doc"] != q["gold_doc"], "hang xom gan phai o van ban KHAC"

    # qid phai duy nhat -> khong cham diem trung.
    assert len({q["qid"] for q in questions}) == len(questions), "qid trung"
    print("selfcheck OK: %d passage, %d cau hoi" % (len(passages), len(questions)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selfcheck", action="store_true", help="kiem tra roi thoat, khong ghi file")
    ap.add_argument("--from-corpus", action="store_true",
                    help="dung lai data/corpus.jsonl thay vi tai lai tu HuggingFace. "
                         "Passage khong doi giua cac ban sua, chi cach lay cau hoi doi.")
    ap.add_argument("--out-suffix", default="",
                    help="ghi ra questions<suffix>.jsonl thay vi ghi de. Dung de dung "
                         "ban UNG VIEN, selfcheck xong moi thay the ban dang dong bang.")
    args = ap.parse_args()

    if args.from_corpus:
        src = OUT / "corpus.jsonl"
        passages = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if x]
        print("nguon      : %s (dung lai, KHONG tai lai HuggingFace)" % src)
    else:
        docs, status = load_source()
        passages = split_articles(docs, status)
    strata = stratify(passages)
    questions = build_questions(strata, N_PER_STRATUM)

    if not args.from_corpus:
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
    if not args.from_corpus:          # dung lai corpus thi khong ghi de chinh no
        with open(OUT / "corpus.jsonl", "w", encoding="utf-8") as f:
            for p in passages:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
    qfile = OUT / ("questions%s.jsonl" % args.out_suffix)
    with open(qfile, "w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    print("da ghi %s" % qfile)


if __name__ == "__main__":
    sys.exit(main())
