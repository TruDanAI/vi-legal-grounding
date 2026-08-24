# -*- coding: utf-8 -*-
"""Vá định danh Điều cho các bộ câu hỏi ĐÃ ĐÓNG BĂNG, thay vì rút mẫu lại.

    python patch_article_ids.py --corpus data/corpus_candidate.jsonl --out-suffix _patched

Vì sao tồn tại: `build_corpus.py` sửa parser hậu tố (7a/7b/11b) làm pool ứng viên
tăng 33 phần tử. `random.shuffle` trên list dài khác đi thì SINH RA HOÁN VỊ KHÁC
HẲN, nên chạy lại builder đổi 527/900 câu — churn cơ học, không phải thay đổi
nghĩa. Script này giữ nguyên mẫu 900 đã đóng băng và chỉ sửa NHÃN bị sai.

Khi nào KHÔNG dùng: nếu chưa có gì được đóng băng thì cứ chạy lại builder cho
sạch khung mẫu; vá chỉ đáng khi việc giữ mẫu có giá trị hơn 0,45% khung bị bỏ sót.
"""
import argparse
import collections
import json
import re
from pathlib import Path

from build_corpus import OUT, canon_article

SUFFIXED = re.compile(r"^(\d+)([a-zđ])$")

# Đáp án vàng RỖNG: câu hỏi được sinh từ một passage KHÔNG TỒN TẠI, nên không có
# bản sửa nào cả — chỉ có bỏ. Liệt kê tường minh chứ không dùng luật "tìm không
# thấy thì bỏ": luật đó fail-open, và lần sau một khoá vàng biến mất vì lý do khác
# sẽ lặng lẽ bốc hơi thay vì làm vỡ script.
VOID_GOLD = {
    "near-13_2022_QH15-135":
        "13/2022/QH15 chỉ có 56 Điều; `Điều 135` là đuôi tiêu đề bị ngắt dòng của "
        "`Điều 55. Sửa đổi, bổ sung / Điều 135 của Bộ luật Tố tụng dân sự`. "
        "Điều 55 thật nay đã hiện ra nhưng nằm ở tầng `exact`, không phải `near`, "
        "nên không thể vá tại chỗ mà giữ được phân tầng.",
}

# Ba ca hậu tố đã đối chiếu nguồn — dùng làm ASSERT cuối, KHÔNG dùng để vá.
KNOWN_SUFFIX_FIX = {"131/2025/QH15": "11b", "37/2024/QH15": "43b", "90/2025/QH15": "29b"}

QUESTION_TMPL = 'Trong %s (số %s), quy định về "%s" nằm ở Điều nào và nội dung ra sao?'


def question_for(p: dict) -> str:
    """Một chỗ duy nhất dựng câu hỏi — builder, patch và verify phải khớp từng ký tự."""
    return QUESTION_TMPL % (p["doc_title"], p["doc_num"], p["heading_raw"])


def qid_for(tag: str, stratum: str, doc_num: str, article: str) -> str:
    """qid suy ra TẤT ĐỊNH từ (split, tầng, số hiệu, Điều chuẩn tắc)."""
    return "%s%s-%s-%s" % ("" if tag == "main" else tag + "-", stratum,
                           doc_num.replace("/", "_"), article)


def load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def build_index(passages: list[dict]) -> dict:
    index = collections.defaultdict(list)
    for p in passages:
        index[(p["doc_num"], p["article"])].append(p)
    return index


def find_suffixed(index: dict, doc: str, base: str, old_heading: str) -> dict:
    """Khoá cũ biến mất -> tìm ĐÚNG MỘT Điều hậu tố cùng gốc, khớp tiêu đề.

    Ràng buộc khớp tiêu đề là thứ ngăn việc đoán mò: nhãn cũ là `b trình tự thủ
    tục...`, nhãn đúng là `trình tự thủ tục...`. Bỏ chữ cái đầu ra phải khớp
    nguyên văn, nếu không thì vỡ ở đây chứ không lặng lẽ gán sai.
    """
    hits = []
    for (dn, art), ps in index.items():
        if dn != doc:
            continue
        m = SUFFIXED.match(art)
        if not m or m.group(1) != base or len(ps) != 1:
            continue
        if old_heading == "%s %s" % (m.group(2), ps[0]["heading"]):
            hits.append((art, ps[0]))
    assert len(hits) == 1, "khong xac dinh duoc Dieu thay the cho %s Dieu %s: %r" % (
        doc, base, [h[0] for h in hits])
    return {"article": hits[0][0], "passage": hits[0][1]}


def patch(questions: list[dict], index: dict, where: dict, tag: str) -> tuple[list[dict], list[dict]]:
    """Sửa định danh Điều sai, rồi DẪN XUẤT LẠI metadata từ kho đã sửa.

    Va chạm phải dẫn xuất lại chứ không chép nguyên: `46/2014/QH13 Điều 7a` trước
    mang tiêu đề `a trách nhiệm của bộ lao động...` nên KHÔNG gộp cùng nhóm tiêu
    đề trùng; sửa hậu tố xong nó mới vào đúng nhóm, và các câu `exact` cùng tiêu
    đề đó thiếu mất một văn bản mồi nhử.
    """
    out, changed, dropped = [], [], []
    for q in questions:
        if q["qid"] in VOID_GOLD:
            dropped.append(q)
            continue
        q = dict(q)
        before = dict(q)
        base = canon_article(q["gold_article"])
        assert base is not None, "gold_article khong doc duoc: %r" % (q["gold_article"],)
        q["gold_article"] = base            # int -> chuoi chuan tac, moi ban ghi

        ps = index.get((q["gold_doc"], base), [])
        if not (len(ps) == 1 and ps[0]["heading"] == q["heading"]):
            assert not ps, "khoa %s/%s van ton tai nhung tieu de lech -> khong phai ca hau to" % (
                q["gold_doc"], base)
            fix = find_suffixed(index, q["gold_doc"], base, q["heading"])
            p = fix["passage"]
            q["gold_article"] = fix["article"]
            q["heading"] = p["heading"]
            q["gold_status"] = p["status_code"]
            q["qid"] = qid_for(tag, q["stratum"], p["doc_num"], fix["article"])

        q["question"] = question_for(index[(q["gold_doc"], q["gold_article"])][0])

        # Tầng là BIẾN ĐỘC LẬP của thí nghiệm, nên nó phải theo kho ĐÃ SỬA. Khi một
        # Điều thật được cứu về, hàng xóm/va chạm của câu khác đổi theo — giữ nhãn cũ
        # chính là giữ lại đúng cái sai số đang đi sửa. Đổi tầng thì qid đổi theo, và
        # được ghi ra thành dòng riêng ở `main()`, không lặng lẽ.
        name, extras = where[(q["gold_doc"], q["gold_article"])]
        if name != q["stratum"]:
            q["stratum"] = name
            q["qid"] = qid_for(tag, name, q["gold_doc"], q["gold_article"])
        for k in ("collision_docs", "collision_count", "nearest_heading", "nearest_doc", "max_jaccard"):
            q.pop(k, None)
        q.update(extras)

        out.append(q)
        if {k: v for k, v in before.items() if k != "gold_article"} != {
                k: v for k, v in q.items() if k != "gold_article"} or str(before["gold_article"]) != q["gold_article"]:
            changed.append({"before": before, "after": q})
    return out, changed, dropped


def verify(questions: list[dict], index: dict, where: dict, tag: str) -> None:
    """Kiểm lại TOÀN BỘ bộ đã vá, không chỉ các dòng vừa sửa.

    Đây là CỔNG CHẶN trước mọi lần gọi API: hỏng ở đây thì dừng, đừng tiêu tiền.
    """
    for q in questions:
        key = (q["gold_doc"], q["gold_article"])
        assert isinstance(q["gold_article"], str) and canon_article(q["gold_article"]) == q["gold_article"]
        ps = index.get(key, [])
        assert len(ps) == 1, "%s: khoa vang tro vao %d doan" % (q["qid"], len(ps))
        assert ps[0]["heading"] == q["heading"], "%s: tieu de lech" % q["qid"]
        assert q["gold_status"] == "CHL" == ps[0]["status_code"], "%s: hieu luc lech" % q["qid"]
        name, extras = where.get(key, (None, None))
        assert name == q["stratum"], "%s: tang %s -> %s trong kho da sua" % (q["qid"], q["stratum"], name)
        assert q["collision_docs"] == extras["collision_docs"], "%s: va cham lech" % q["qid"]
        assert q["collision_count"] == len(q["collision_docs"]) + 1, "%s: collision_count lech" % q["qid"]
        assert (q["stratum"] == "exact") == bool(q["collision_docs"]), "%s: tang/va cham nghich" % q["qid"]

        # 3.1 Bằng chứng `near` phải ĐẦY ĐỦ và khớp kho đã sửa, không chỉ có mặt.
        for f in ("nearest_heading", "nearest_doc", "max_jaccard"):
            if q["stratum"] == "near":
                assert q.get(f) == extras[f], "%s: %s lech (%r != %r)" % (
                    q["qid"], f, q.get(f), extras.get(f))
            else:
                assert f not in q, "%s: tang %s con giu %s cu" % (q["qid"], q["stratum"], f)

        # 3.2 Câu hỏi phải dựng lại được TỪ passage vàng hiện tại. Đây là thứ bắt
        # được ca "đã sửa Điều nhưng câu hỏi vẫn hỏi `b. Chuyển đổi...`".
        assert q["question"] == question_for(ps[0]), (
            "%s: cau hoi lech voi passage vang | co=%r | can=%r"
            % (q["qid"], q["question"], question_for(ps[0])))

        # 3.3 qid phải suy ra tất định từ (split, tầng, số hiệu, Điều) — không hard-code.
        assert q["qid"] == qid_for(tag, q["stratum"], q["gold_doc"], q["gold_article"]), (
            "%s: qid khong khop (tang, so hieu, Dieu) -> phai la %s" % (
                q["qid"], qid_for(tag, q["stratum"], q["gold_doc"], q["gold_article"])))

    assert len({q["qid"] for q in questions}) == len(questions), "qid trung"
    assert len({(q["gold_doc"], q["gold_article"]) for q in questions}) == len(questions), "khoa trung"
    print("  %-12s verify OK: %d cau, khoa vang duy nhat, tang/va cham/`near`/cau hoi/qid khop kho"
          % (tag, len(questions)))


def verify_cross_split(sets: dict) -> None:
    """3.4 Ba bộ phải RỜI khoá nhau: một Điều chỉ được thuộc đúng một split."""
    keys = {t: {(q["gold_doc"], q["gold_article"]) for q in qs} for t, qs in sets.items()}
    for a, b in (("main", "dev"), ("main", "pilot"), ("dev", "pilot")):
        overlap = keys[a] & keys[b]
        assert not overlap, "%s/%s dung chung %d khoa: %s" % (a, b, len(overlap), sorted(overlap)[:5])
    print("  cross-split disjointness OK (main %d / dev %d / pilot %d, khong khoa nao dung chung)"
          % (len(keys["main"]), len(keys["dev"]), len(keys["pilot"])))


def verify_known_suffix(sets: dict, index: dict, where: dict) -> None:
    """3.5 Ba ca hậu tố đã đối chiếu nguồn — ASSERT cuối, không phải đường vá."""
    main = {q["qid"]: q for q in sets["main"]}
    for doc, art in sorted(KNOWN_SUFFIX_FIX.items()):
        qid = qid_for("main", "none", doc, art)
        q = main.get(qid)
        assert q is not None, "thieu cau hau to da biet: %s" % qid
        ps = index[(doc, art)]
        assert len(ps) == 1, "%s: khoa vang khong duy nhat" % qid
        assert q["heading"] == ps[0]["heading"], "%s: tieu de lech" % qid
        assert q["gold_status"] == "CHL", "%s: khong con CHL" % qid
        assert where[(doc, art)][0] == "none", "%s: khong con tang none" % qid
        # Chữ cái hậu tố không được còn trôi trong tiêu đề/câu hỏi.
        assert not q["heading"].startswith(art[-1] + " "), "%s: chu '%s' con troi o tieu de" % (qid, art[-1])
        assert q["question"] == question_for(ps[0]), "%s: cau hoi lech" % qid
        # Điều trần cũ (11/43/29) không được còn là đáp án vàng của câu này.
        bare = art[:-1]
        assert (doc, bare) != (q["gold_doc"], q["gold_article"]), "%s: van dung Dieu tran %s" % (qid, bare)
        print("     %-14s Dieu %-4s OK  tang=none CHL  %r" % (doc, art, q["heading"][:52]))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corpus", default="data/corpus_candidate.jsonl")
    ap.add_argument("--out-suffix", default="_patched")
    ap.add_argument("--verify-only", action="store_true",
                    help="chi KIEM ba bo dang nam tren dia, khong va, khong ghi. Day la "
                         "cong chan truoc TOKEN-PILOT: hong o day thi dung goi API.")
    args = ap.parse_args()

    from build_corpus import stratify
    passages = load(Path(args.corpus))
    index = build_index(passages)
    where = {}
    for name, items in stratify(passages).items():
        for p, extras in items:
            where[(p["doc_num"], p["article"])] = (name, extras)
    print("kho       : %s (%d passage)" % (args.corpus, len(passages)))

    sets = {}
    for tag, fname in (("main", "questions.jsonl"),
                       ("dev", "dev_questions.jsonl"),
                       ("pilot", "token_pilot_questions.jsonl")):
        rows = load(OUT / fname)
        if args.verify_only:
            verify(rows, index, where, tag)
            sets[tag] = rows
            continue
        patched, changed, dropped = patch(rows, index, where, tag)
        verify(patched, index, where, tag)
        sets[tag] = patched
        print("  %-12s %d cau (tu %d), sua %d, BO %d" % (tag, len(patched), len(rows),
                                                         len(changed), len(dropped)))
        for q in dropped:
            print("     BO %s -- dap an vang RONG" % q["qid"])
            print("        %s" % VOID_GOLD[q["qid"]])
        for c in changed:
            b, a = c["before"], c["after"]
            print("     %s" % b["qid"])
            for k in sorted(set(b) | set(a)):
                if b.get(k) != a.get(k):
                    print("        %-16s %r -> %r" % (k, b.get(k), a.get(k)))

        dest = OUT / fname.replace(".jsonl", "%s.jsonl" % args.out_suffix)
        with open(dest, "w", encoding="utf-8") as f:
            for q in patched:
                f.write(json.dumps(q, ensure_ascii=False) + chr(10))
        print("  da ghi %s" % dest.name)

    verify_cross_split(sets)
    print("  ba ca hau to da biet:")
    verify_known_suffix(sets, index, where)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
