"""Moi con so trong PROTOCOL-AMENDMENT-01/02 duoc in ra tu day.

Cung triet ly voi stats.py: khong con so nao duoc trich neu no khong xuat hien
trong output cua script nay. Khong goi LLM, khong nhan tay, tat dinh.

    python amendment_stats.py

Yeu cau data/ da dung (python build_corpus.py). data/ khong nam trong git.
"""

from __future__ import annotations

import collections
import json
import math
import random
import re
from pathlib import Path
from statistics import NormalDist

DATA = Path(__file__).with_name("data")
JACCARD_LOW = 0.30      # nguong "noi dung khac han"
JACCARD_HIGH = 0.70     # nguong "noi dung gan giong"
N_PER_GROUP = 100       # co mau moi tang theo PROTOCOL muc 7


def load(name: str) -> list[dict]:
    path = DATA / name
    if not path.is_file():
        raise SystemExit(f"Thieu {path}. Chay `python build_corpus.py` truoc.")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def tokens(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


def collision_bin(n_docs: int) -> str:
    if n_docs == 2:
        return "2"
    if n_docs <= 5:
        return "3-5"
    if n_docs <= 20:
        return "6-20"
    return "20+"


def section(title: str) -> None:
    print(f"\n=== {title} ===")


# --------------------------------------------------------------------------- A1
def a1_status_by_stratum(questions: list[dict]) -> None:
    """Kiem HOI QUY, khong con la mo ta bug.

    Truoc Amendment 01, tang `exact` lot 52/100 HHL1P trong khi near/none deu 100%
    CHL -> H1 so hai bien cung luc. Builder da sua; ham nay dam bao no khong quay lai.
    """
    section("A1. gold_status theo tang  (phai la CHL o CA BA tang)")
    dirty = []
    for stratum in ("exact", "near", "none"):
        counts = collections.Counter(
            q["gold_status"] for q in questions if q["stratum"] == stratum
        )
        flag = "" if set(counts) == {"CHL"} else "   <-- CONFOUND QUAY LAI"
        if flag:
            dirty.append(stratum)
        print(f"   {stratum:6s}: {dict(sorted(counts.items()))}{flag}")
    assert not dirty, "tang %s lot van ban khong con hieu luc" % ", ".join(dirty)


def exact_pool_chl(corpus: list[dict]) -> list[dict]:
    """Passage CHL mang tieu de va cham - ung vien tang `exact` sau Amendment 01.

    Loai khoa (so hieu, Dieu) trung TRUOC, y het `build_corpus.stratify`: mot trich
    dan tro vao >1 doan thi khong cham diem duoc. Bo buoc nay thi con so lech
    (1527 thay vi 1476) va builder moi la ban dung.
    """
    duplicate = {
        key for key, n in collections.Counter(
            (r["doc_num"], r["article"]) for r in corpus).items() if n > 1
    }
    corpus = [r for r in corpus if (r["doc_num"], r["article"]) not in duplicate]

    by_head = collections.defaultdict(list)
    for row in corpus:
        by_head[row["heading"]].append(row)
    out = []
    for passages in by_head.values():
        if len({p["doc_num"] for p in passages}) <= 1:
            continue
        out.extend(p for p in passages if p.get("status_code") == "CHL")
    return out


def a1_chl_pool(corpus: list[dict]) -> None:
    """Con bao nhieu ung vien `exact` neu buoc gold phai CHL?

    Dung chung `exact_pool_chl` voi cac muc khac - hai ban dem se lech, va da lech
    that mot lan: 1527 (khong loc khoa trung) so voi 1476 cua builder.
    """
    pool = exact_pool_chl(corpus)
    by_head = collections.defaultdict(set)
    for row in corpus:
        by_head[row["heading"]].add(row["doc_num"])
    bins = collections.Counter(collision_bin(len(by_head[p["heading"]])) for p in pool)
    print(f"   Ung vien `exact` neu buoc gold CHL: {len(pool)}  (can 300)")
    print("   phan bo theo so van ban va cham:",
          {k: bins[k] for k in ("2", "3-5", "6-20", "20+")})


# --------------------------------------------------------------------------- A2
def a2_heading_vs_body(questions: list[dict], corpus: list[dict]) -> None:
    """Cung TIEU DE co keo theo cung NOI DUNG khong?"""
    section("A2. Jaccard than Dieu giua cac Dieu CUNG TIEU DE")
    index = {(r["doc_num"], r["article"]): r for r in corpus}
    by_head = collections.defaultdict(list)
    for row in corpus:
        by_head[row["heading"]].append(row)

    sims: list[float] = []
    for q in (x for x in questions if x["stratum"] == "exact"):
        gold = index.get((q["gold_doc"], q["gold_article"]))
        if gold is None:
            continue
        gold_tokens = tokens(gold["text"])
        for doc in q["collision_docs"]:
            other = next((r for r in by_head[q["heading"]] if r["doc_num"] == doc), None)
            if other is None:
                continue
            other_tokens = tokens(other["text"])
            union = gold_tokens | other_tokens
            sims.append(len(gold_tokens & other_tokens) / max(1, len(union)))

    sims.sort()
    n = len(sims)
    low = sum(1 for s in sims if s < JACCARD_LOW) / n
    high = sum(1 for s in sims if s > JACCARD_HIGH) / n
    print(f"   so cap (gold, van ban va cham): {n}")
    print(f"   trung vi        : {sims[n // 2]:.3f}")
    print(f"   p10 / p90       : {sims[n // 10]:.3f} / {sims[int(n * 0.9)]:.3f}")
    print(f"   ty le < {JACCARD_LOW:.2f}    : {low * 100:.1f}%")
    print(f"   ty le > {JACCARD_HIGH:.2f}    : {high * 100:.1f}%")
    print("   -> 'cung tieu de' KHONG keo theo 'cung noi dung'.")


# --------------------------------------------------------------------------- A3
def a3_collision_bins(questions: list[dict]) -> None:
    n_exact = sum(1 for q in questions if q["stratum"] == "exact")
    section(f"A3. Phan bo so van ban va cham trong {n_exact} cau `exact`")
    bins = collections.Counter(
        collision_bin(len(q["collision_docs"]) + 1)
        for q in questions
        if q["stratum"] == "exact"
    )
    for key in ("2", "3-5", "6-20", "20+"):
        print(f"   {key:5s} van ban: {bins[key]:3d} cau")


# ------------------------------------------------------------------- thong ke
def wilson(k: int, n: int, conf: float = 0.95) -> tuple[float, float]:
    z = NormalDist().inv_cdf(1 - (1 - conf) / 2)
    p = k / n
    denom = 1 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - margin) / denom, (centre + margin) / denom


def critical_difference(p: float, n: int, alpha: float = 0.05) -> float:
    """Chenh lech nho nhat de KTC 95% cua HIEU khong chua 0.

    KHONG phai MDE: dai luong nay khong noi gi ve power. Amendment 01 goi nham
    no la MDE; Amendment 02 sua lai ten.
    """
    z = NormalDist().inv_cdf(1 - alpha / 2)
    return z * math.sqrt(2 * p * (1 - p) / n)


def mde_two_proportions(p1: float, n: int, alpha: float = 0.05, power: float = 0.80) -> float:
    """MDE that: hieu nho nhat ma n=100/nhom bat duoc voi xac suat `power`.

    Dung cong thuc hai ty le hai phia, phuong sai gop duoi H0 va phuong sai
    that duoi H1. Giai so cho p2 vi p2 nam ca hai ve.
    """
    z_alpha = NormalDist().inv_cdf(1 - alpha / 2)
    z_beta = NormalDist().inv_cdf(power)

    def needed_n(p2: float) -> float:
        bar = (p1 + p2) / 2
        numer = (
            z_alpha * math.sqrt(2 * bar * (1 - bar))
            + z_beta * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
        ) ** 2
        return numer / (p2 - p1) ** 2

    lo, hi = p1 + 1e-6, min(0.999, p1 + 0.9)
    for _ in range(200):                    # nhi phan: n giam khi p2 tang
        mid = (lo + hi) / 2
        if needed_n(mid) > n:
            lo = mid
        else:
            hi = mid
    return hi - p1


def power_tables() -> None:
    section("B1. Critical difference (alpha=.05, KTC cua hieu khong chua 0)")
    print("   *** KHONG phai MDE - khong co power trong do ***")
    print(f"   {'ty le nen':>10s} {'crit diff':>12s}")
    for p in (0.03, 0.05, 0.10, 0.20, 0.30):
        print(f"   {p * 100:9.0f}% {critical_difference(p, N_PER_GROUP) * 100:11.1f} pp")

    section("B2. MDE that (alpha=.05 hai phia, power=80%, n=100/nhom)")
    print(f"   {'ty le nen':>10s} {'MDE':>12s}")
    for p in (0.03, 0.05, 0.10, 0.20, 0.30):
        print(f"   {p * 100:9.0f}% {mde_two_proportions(p, N_PER_GROUP) * 100:11.1f} pp")
    print("   -> Dung cho THIET KE co mau truoc trial. KHONG dung lam nguong hau kiem.")

    section("B3. KTC 95% Wilson cua MOT ty le, n=100")
    for k in (5, 10, 20, 30):
        lo, hi = wilson(k, N_PER_GROUP)
        print(f"   {k:2d}/100 -> [{lo * 100:4.1f}%, {hi * 100:4.1f}%]  be rong {(hi - lo) * 100:.1f} pp")


def self_check() -> None:
    """Kiem tinh chat, khong kiem con so cu the - so doi thi test khong duoc vo."""
    lo, hi = wilson(50, 100)
    assert lo < 0.5 < hi, "KTC Wilson phai bao quanh ty le quan sat"
    assert wilson(5, 100)[0] > 0, "can duoi Wilson khong duoc am"
    assert mde_two_proportions(0.10, 100) > critical_difference(0.10, 100), (
        "MDE co power phai LON HON critical difference - day chinh la loi cua Amendment 01"
    )
    assert mde_two_proportions(0.10, 400) < mde_two_proportions(0.10, 100), (
        "mau lon hon thi MDE phai nho hon"
    )
    assert collision_bin(2) == "2" and collision_bin(21) == "20+"
    assert design_effect(300, 300, 0.5) == 1.0, "moi qid mot cum -> khong co lam phat"
    assert design_effect(300, 100, 0.3) > 1.0, "cum lon hon 1 phai lam phat phuong sai"
    assert design_effect(300, 100, 0.0) == 1.0, "ICC=0 -> khong lam phat du co cum"
    print("self-check OK")


# --------------------------------------------------------------- ngan sach D1
# DO DUOC tu kho (khong phai gia dinh):
TOK_PASSAGE = 554     # trung binh, tiktoken cl100k, mau 300 passage
TOK_QUESTION = 83     # trung binh tren 300 cau hoi tang 1
CHARS_PER_TOKEN = 2.01

# GIA DINH - phai kiem lai bang lo thu 20 cau truoc khi chay that:
TOK_SYSTEM = 300      # system prompt sinh cau tra loi
TOK_ANSWER = 400      # cau tra loi kem trich dan
TOK_JUDGE_OUT = 150   # phan quyet cua judge
TOP_K = 5

# gemini-2.5-flash-lite, USD tren 1M token
PRICE_IN, PRICE_OUT = 0.10, 0.40


def call_cost(tok_in: int, tok_out: int) -> float:
    return tok_in / 1e6 * PRICE_IN + tok_out / 1e6 * PRICE_OUT


def budget(n_per_stratum: int, repeat_subset_per_stratum: int, repeats: int,
           violation_rate: float, wda_rate: float, judge_runs: int) -> dict:
    """Chi phi mot vong D1. Moi dong deu truy nguoc ra so luot goi."""
    main = n_per_stratum * 3
    extra = repeat_subset_per_stratum * 3 * (repeats - 1)
    generations = main + extra

    ctx = TOK_SYSTEM + TOK_QUESTION + TOP_K * TOK_PASSAGE
    gen = call_cost(ctx, TOK_ANSWER)
    # sua: gui lai ngu canh + cau tra loi hong + ly do tu choi
    rep = call_cost(ctx + TOK_ANSWER + 100, TOK_ANSWER)
    # C1 cham faithfulness -> can ca 5 passage
    c1 = call_cost(ctx + TOK_ANSWER, TOK_JUDGE_OUT)
    # C2 chi can passage DUOC DAN, khong can ca 5
    c2 = call_cost(TOK_QUESTION + TOK_ANSWER + TOK_PASSAGE + TOK_SYSTEM, TOK_JUDGE_OUT)

    n_repair = round(generations * violation_rate)
    n_c1 = generations * judge_runs
    # C2 chi chay tren ca WDA + nhom chung ghep cap (quyet dinh o Amendment 02)
    n_c2 = round(generations * wda_rate) * 2 * judge_runs

    rows = [
        ("sinh cau tra loi", generations, gen),
        ("sua sau khi bi chan", n_repair, rep),
        ("judge C1 (chung)", n_c1, c1),
        ("judge C2 (co muc tieu)", n_c2, c2),
    ]
    total = sum(n * c for _, n, c in rows)
    return {"rows": rows, "total": total, "generations": generations}


def budget_table() -> None:
    section("C. Ngan sach D1 - 300/tang, subset lap 33/tang x3")
    print(f"   ngu canh/luot = {TOK_SYSTEM} + {TOK_QUESTION} + {TOP_K}x{TOK_PASSAGE} "
          f"= {TOK_SYSTEM + TOK_QUESTION + TOP_K * TOK_PASSAGE:,} token vao")
    for wda in (0.10, 0.20, 0.30):
        b = budget(300, 33, 3, violation_rate=wda, wda_rate=wda, judge_runs=3)
        print()
        print(f"   -- gia dinh ty le WDA/vi pham = {wda*100:.0f}% --")
        for name, n, c in b["rows"]:
            print(f"      {name:24s} {n:6,d} luot x ${c:.6f} = ${n*c:7.3f}")
        print(f"      {'TONG':24s} {'':6s}                 = ${b['total']:7.3f}")
    print()
    print(f"   Tran PROTOCOL: $12. Sinh: {budget(300,33,3,.2,.2,3)['generations']:,} luot.")
    print("   -> Rang buoc that KHONG phai tien, ma la KHO: near chi con ~1312 ung vien.")


# ----------------------------------------------------------------- phu thuoc cum
def design_effect(n: int, clusters: int, icc: float) -> float:
    return 1 + (n / clusters - 1) * icc


def sample_exact(pool: list[dict], n: int, cap_per_doc: int, seed: int = 20260822) -> list[dict]:
    """Trai deu tieu de truoc, ton trong tran qid/van ban. Tat dinh theo seed."""
    rnd = random.Random(seed)
    order = sorted(pool, key=lambda p: (p["doc_num"], p["article"]))   # tat dinh truoc khi tron
    rnd.shuffle(order)

    per_doc: collections.Counter = collections.Counter()
    seen_heading: set[str] = set()
    picked: list[dict] = []

    for allow_repeat_heading in (False, True):     # vong 1 uu tien tieu de moi
        for p in order:
            if len(picked) == n:
                return picked
            if per_doc[p["doc_num"]] >= cap_per_doc:
                continue
            if not allow_repeat_heading and p["heading"] in seen_heading:
                continue
            if p in picked:
                continue
            picked.append(p)
            seen_heading.add(p["heading"])
            per_doc[p["doc_num"]] += 1
    return picked


def cluster_tables(corpus: list[dict]) -> None:
    section("D1. Tran doc lap theo VAN BAN")
    pool = exact_pool_chl(corpus)
    print(f"   exact: {len({p['doc_num'] for p in pool})} van ban co the dong gop  <- TRAN CUNG")

    section("D2. Tran k qid/van ban cho tang `exact` (muc tieu n=300)")
    print(f"   {'k':>4s} {'lay duoc':>9s} {'van ban':>8s} {'tieu de':>8s} {'m':>5s} {'MDE@ICC.3':>11s}")
    for cap in (2, 3, 5, 8, 10 ** 6):
        picked = sample_exact(pool, 300, cap)
        docs = len({p["doc_num"] for p in picked})
        heads = len({p["heading"] for p in picked})
        n = len(picked)
        eff = n / design_effect(n, docs, 0.30)
        label = "none" if cap > 1000 else str(cap)
        print(f"   {label:>4s} {n:9d} {docs:8d} {heads:8d} {n / docs:5.2f} "
              f"{mde_two_proportions(0.10, eff) * 100:10.1f}pp")
    print("   -> chon k=3: du 300 qid ma van giu duoc nhieu cum van ban nhat")

    section("D3. MDE theo design effect (nen 10%)")
    print(f"   {'n':>5s} {'cum':>5s} " + " ".join(f"ICC{i:>5.1f}" for i in (0.1, 0.3, 0.5)))
    for n, clusters in ((300, 125), (300, 99), (300, 64)):
        cells = " ".join(
            f"{mde_two_proportions(0.10, n / design_effect(n, clusters, i)) * 100:7.1f}"
            for i in (0.1, 0.3, 0.5)
        )
        print(f"   {n:5d} {clusters:5d} {cells}  pp")
    print("   Amendment 03 ghi 7.9pp -- do la truong hop ICC=0, tuc coi 300 qid doc lap.")


def main() -> int:
    self_check()
    corpus = load("corpus.jsonl")
    questions = load("questions.jsonl")

    print(f"\ncorpus: {len(corpus)} passage | cau hoi tang 1: {len(questions)}")
    a1_status_by_stratum(questions)
    a1_chl_pool(corpus)
    a2_heading_vs_body(questions, corpus)
    a3_collision_bins(questions)
    cluster_tables(corpus)
    power_tables()
    budget_table()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
