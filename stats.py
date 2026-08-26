"""Nguon su that duy nhat cho moi con so D1 trich trong CV / README / PROTOCOL.

Moi con so in ra deu kem DINH NGHIA. Khong con so nao duoc trich o noi khac
neu no khong xuat hien trong output cua file nay.

    python stats.py
"""
import collections
import json
import pathlib

DATA = pathlib.Path(__file__).parent / "data"


def load(name):
    with open(DATA / name, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def shared_headings(rows):
    """Tieu de Dieu xuat hien o >=2 van ban KHAC NHAU -> (so tieu de, so passage)."""
    docs_of = collections.defaultdict(set)
    count_of = collections.Counter()
    for r in rows:
        docs_of[r["heading"]].add(r["doc_num"])
        count_of[r["heading"]] += 1
    shared = [h for h, d in docs_of.items() if len(d) >= 2]
    return len(shared), sum(count_of[h] for h in shared), docs_of


def main():
    corpus = load("corpus.jsonl")
    questions = load("questions.jsonl")

    # Khoa (so hieu, Dieu) trung: mot van ban co 2+ dong cung so Dieu.
    # Khong the quy trach nhiem dap an vang -> loai TOAN BO cac dong do.
    key_count = collections.Counter((r["doc_num"], r["article"]) for r in corpus)
    dup_keys = {k for k, c in key_count.items() if c >= 2}
    dup_rows = sum(key_count[k] for k in dup_keys)
    gold_pool = [r for r in corpus if (r["doc_num"], r["article"]) not in dup_keys]

    n_all, i_all, docs_of = shared_headings(corpus)
    n_gold, i_gold, _ = shared_headings(gold_pool)

    rows = [
        ("van ban co passage",
         "doc_num phan biet CON LAI sau loc heading>=8 / body>=200",
         len({r["doc_num"] for r in corpus})),
        ("van ban trong nguon",
         "so ban ghi parquet TRUOC loc -- chay build_corpus.py --selfcheck de xac nhan",
         "306 (khong doc duoc tu corpus.jsonl)"),
        ("passage",
         "so dong corpus.jsonl = so Dieu qua bo loc",
         len(corpus)),
        ("khoa (so hieu, Dieu) trung",
         "so KHOA phan biet xuat hien >=2 lan (khong phai so dong)",
         len(dup_keys)),
        ("dong bi loai vi trung khoa",
         "tong so dong nam trong cac khoa tren",
         dup_rows),
        ("passage dung lam dap an vang",
         "passage - dong bi loai vi trung khoa",
         len(gold_pool)),
        ("tieu de dung chung (toan corpus)",
         "heading xuat hien o >=2 van ban, tinh tren CA corpus",
         n_all),
        ("  -> so passage tuong ung",
         "tong so passage mang cac heading do",
         i_all),
        ("tieu de dung chung (kho vang)",
         "nhu tren nhung tinh tren kho DAP AN VANG -- day la tang `exact`",
         n_gold),
        ("  -> so passage tuong ung",
         "= so ung vien tang `exact` trong PROTOCOL muc 2",
         i_gold),
        ("cau hoi tang 1",
         "so dong questions.jsonl",
         len(questions)),
    ]

    w = max(len(n) for n, _, _ in rows)
    print("=== D1 / vi-legal-grounding — thong ke chinh thuc ===\n")
    for name, defn, val in rows:
        print("%-*s : %s" % (w, name, val))
        print("%-*s   ^ %s" % (w, "", defn))
    print("\n=== Bay attribution lon nhat -- heading -> so van ban, tinh tren TOAN corpus ===")
    for h, d in sorted(docs_of.items(), key=lambda kv: -len(kv[1]))[:5]:
        print("  %-34s %d van ban" % ('"%s"' % h, len(d)))

    # self-check: cac con so phai cong khop, khong duoc lech
    assert len(gold_pool) + dup_rows == len(corpus)
    assert n_gold <= n_all and i_gold <= i_all
    # Co mau lay tu build_corpus, khong nhap tay lan hai: Amendment 03 nang
    # 100 -> 300 moi tang, va mot hang so thu hai o day se lech ngay lap tuc.
    # Amendment 05 chot cac tang o 301/299/299 = 899, khong con N_PER_STRATUM*3.
    N_FROZEN = 899
    assert len(questions) == N_FROZEN, (len(questions), N_FROZEN)
    print("\nself-check: OK")


if __name__ == "__main__":
    main()
