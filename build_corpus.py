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
# `(\d+[a-zđ]?)` chu khong phai `(\d+)`: luat sua doi CHEN Dieu moi vao giua bang
# hau to chu cai -- 7a, 7b, 11b, 6đ. Ban cu bat moi so, day chu "b" sang tieu de,
# nen `Dieu 11b. Chuyen doi so...` thanh article=11 + heading="b chuyen doi so...".
# `\s*` DUNG TRUOC `[\.\:]?`: nguon ngat dong ca giua so va dau cham -- nguyen
# van `Điều 45` xuong dong roi moi `. Dẫn độ lại`. Bat dau cham TRUOC khoang trang
# thi 198 Dieu that mat dau phan cach, roi bi loai nham nhu manh cau.
ART = re.compile(r"^#{0,6}\s*\*{0,2}Điều\s+(\d+[a-zđ]?)\s*([\.\:]?)\s*\*{0,2}\s*(.*)$", re.M)
ART_ID = re.compile(r"^(\d+)([a-zđ]?)$")


def opens_an_article(punct: str, heading_raw: str) -> bool:
    """`^Điều N` GIUA cau van cung khop ART, vi van ban nguon ngat dong mem.

    Vi du that: `Điều 55. Sửa đổi, bổ sung` xuong dong `Điều 135 của Bộ luật Tố
    tụng dân sự` -- mot tieu de bi be doi. `^` an vao dong sau, sinh ra `Điều 135` KHONG TON TAI
    trong luat 56 Dieu, dong thoi nuot mat than that cua Dieu 55 (than con lai ngan
    hon MIN_BODY nen Dieu 55 BIEN MAT khoi kho).

    Chi loai DUNG HAI hinh dang da doi chieu voi nguon, va chi khi KHONG co `.`/`:`:
      * tieu de mo dau bang CHU THUONG  -> `Điều 5 của Luật này`, `Điều 206 và Điều 207...`
      * tieu de mo dau bang DAU PHAY    -> `Điều 8, Điều 10, Điều 11, ...` (dong liet ke)

    KHONG loai tieu de mo dau bang CHU SO: Hien phap 2013 viet `Điều 35` roi xuong
    dong `1. Công dân...` -- do la Dieu that, khong phai manh cau.
    """
    return bool(punct) or not (heading_raw[:1].islower() or heading_raw[:1] == ",")


def canon_article(raw) -> str | None:
    """Dinh danh Dieu chuan tac, luon la CHUOI: 7 -> "7", "07" -> "7", " 11B " -> "11b".

    Vi sao chuoi: `int("11b")` no ValueError, con `int(re.match(r"\\d+"))` bop no
    thanh 11 -- ca hai deu lam mat dinh danh that. Tra None khi khong doc duoc, de
    ben goi tu quyet (builder thi bo qua, scorer thi PARSE_FAIL).
    """
    s = unicodedata.normalize("NFC", str(raw)).strip().lower()
    m = ART_ID.match(s)
    return "%d%s" % (int(m.group(1)), m.group(2)) if m else None


def article_sort_key(a: str):
    """Sap xep tu nhien: 2 < 11 < 11b. Sap xep chuoi thuan cho 11 < 2."""
    m = ART_ID.match(a)
    return (int(m.group(1)), m.group(2)) if m else (10 ** 9, str(a))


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
        # Loc TRUOC khi cat: mot khop gia con nuot mat than cua Dieu that dung
        # truoc no (`end` dung o khop ke tiep), nen bo sau khi cat la khong du.
        ms = [m for m in ART.finditer(content)
              if opens_an_article(m.group(2), m.group(3).strip())]
        for i, m in enumerate(ms):
            end = ms[i + 1].start() if i + 1 < len(ms) else len(content)
            body = content[m.start():end].strip()
            head = norm(m.group(3))
            art = canon_article(m.group(1))
            if art is None or len(head) < MIN_HEAD or len(body) < MIN_BODY:
                continue
            sc, ef, et = status.get(d["id"], (None, None, None))
            out.append({
                "doc_num": d["id"],
                "doc_title": d["title"],
                "doc_type": d["type"],
                "status_code": sc,        # CHL=con hieu luc, HHL1P=het mot phan, CCHL=chua hieu luc
                "eff_from": ef,
                "eff_to": et,
                "article": art,
                "heading": head,
                "heading_raw": m.group(3).strip(),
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
        # Pha hoa TAT DINH. Ban cu giu `j > best` roi duyet dict, nen khi hai tieu
        # de hoa dung diem thi ke duoc ghi phu thuoc THU TU DONG trong corpus.jsonl
        # -- sua 49 tieu de hau to la du lat nguoc 3 ban ghi `near`. Sap xep theo
        # (-j, tieu de, van ban) thi ket qua khong con phu thuoc thu tu dau vao.
        cands = []
        for g, n_shared in shared.items():
            if g == h:
                continue
            j = n_shared / (len(a) + len(tokens[g]) - n_shared)
            if j < JACCARD_NEAR:
                continue
            others = sorted({p["doc_num"] for p in by_head[g] if p["doc_num"] != own_doc})
            if not others:
                continue
            # Xep hang bang j THO. Lam tron truoc khi so la mot phep pha hoa khac:
            # 0.66664 va 0.66666 cung ra 0.6667, roi thu tu chu cai quyet dinh nham
            # ke thang. Lam tron 4 so chi khi GHI ra metadata mo ta.
            cands.append((-j, g, others[0]))
        if not cands:
            return None
        neg_j, g, other = min(cands)
        return {"nearest_heading": g, "nearest_doc": other, "max_jaccard": round(-neg_j, 4)}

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
            # `ps[0]` la thu tu dong trong corpus.jsonl: mot tieu de co the ung voi
            # NHIEU Dieu trong CUNG mot van ban, va khi do ung vien duoc chon phu
            # thuoc thu tu doc file. Chot theo so Dieu nho nhat -- trung voi hanh vi
            # cu khi doc xuoi, nhung khong con lat khi thu tu dau vao thay doi.
            p = min(ps, key=lambda x: (x["doc_num"], article_sort_key(x["article"])))
            if p["status_code"] != "CHL":
                continue          # tang near/none chi lay van ban con hieu luc
            evidence = near_evidence(h, p["doc_num"])
            base = {"collision_docs": [], "collision_count": 1}
            if evidence:
                strata["near"].append((p, {**base, **evidence}))
            else:
                strata["none"].append((p, base))
    return strata


def check_determinism(passages):
    """`stratify` phai cho KET QUA Y HET khi dao nguoc thu tu dong dau vao.

    Dao nguoc la phep nhieu sac nhat cho lop loi "phu thuoc thu tu chen dict".
    Chinh lop loi nay da lam 3 ban ghi `near` lat hang xom khi 49 tieu de duoc sua.
    """
    def flat(rows):
        out = {}
        for name, items in stratify(rows).items():
            for p, extras in items:
                out[(p["doc_num"], p["article"])] = (name, extras)
        return out
    a, b = flat(passages), flat(list(reversed(passages)))
    assert a.keys() == b.keys(), "dao thu tu lam doi TAP ung vien: %d vs %d" % (len(a), len(b))
    bad = [k for k in a if a[k] != b[k]]
    assert not bad, "dao thu tu lam doi %d ban ghi, vd %s: %s vs %s" % (
        len(bad), bad[0], a[bad[0]], b[bad[0]])
    print("determinism OK: %d ung vien, dao nguoc thu tu dong cho ket qua y het" % len(a))


def pick_with_doc_cap(pool, n_per, cap, rnd):
    """Trai deu TIEU DE truoc, va khong van ban nao qua `cap` cau hoi.

    Amendment 04 muc 1: lay theo passage khong trang thi 300 qid don ve ~99 van ban
    (co van ban 36 cau) -> phuong sai bi danh gia thap. Lay 1 qid/tieu de lai lam
    cum van ban TE HON (64 van ban) vi tieu de va cham don ve vai luat lon. Tran
    theo van ban la thu duy nhat chan duoc ca hai.
    """
    order = sorted(pool, key=lambda x: (x[0]["doc_num"], article_sort_key(x[0]["article"])))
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
                "qid": "%s-%s-%s" % (name, p["doc_num"].replace("/", "_"), p["article"]),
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
    # Dinh danh Dieu phai la CHUOI chuan tac va tu chuan hoa lai chinh no (idempotent).
    for p in passages:
        assert isinstance(p["article"], str), "article phai la chuoi: %r" % (p["article"],)
        assert canon_article(p["article"]) == p["article"], "article chua chuan tac: %r" % (p["article"],)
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
    ap.add_argument("--determinism", action="store_true",
                    help="kiem `stratify` khong phu thuoc thu tu dong, roi thoat")
    ap.add_argument("--from-corpus", action="store_true",
                    help="dung lai data/corpus.jsonl thay vi tai lai tu HuggingFace. "
                         "Passage khong doi giua cac ban sua, chi cach lay cau hoi doi.")
    ap.add_argument("--out-suffix", default="",
                    help="ghi ra corpus<suffix>.jsonl + questions<suffix>.jsonl thay vi ghi de. "
                         "Dung de dung ban UNG VIEN, doi chieu xong moi thay ban dang dong bang.")
    ap.add_argument("--corpus-in", default="corpus.jsonl",
                    help="file kho de doc lai khi dung --from-corpus")
    args = ap.parse_args()

    if args.from_corpus:
        src = OUT / args.corpus_in
        passages = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if x]
        print("nguon      : %s (dung lai, KHONG tai lai HuggingFace)" % src)
    else:
        docs, status = load_source()
        passages = split_articles(docs, status)
    if args.determinism:
        check_determinism(passages)
        return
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
        cfile = OUT / ("corpus%s.jsonl" % args.out_suffix)
        with open(cfile, "w", encoding="utf-8") as f:
            for p in passages:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
        print("da ghi %s" % cfile)
    qfile = OUT / ("questions%s.jsonl" % args.out_suffix)
    with open(qfile, "w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    print("da ghi %s" % qfile)


if __name__ == "__main__":
    sys.exit(main())
