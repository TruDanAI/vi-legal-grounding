# -*- coding: utf-8 -*-
"""
Tang 2 - 30 cau hoi THAT, viet theo cach nguoi thuong hoi.

Khac Tang 1 o dung mot cho, va cho do doi ca muc dich:
    Tang 1: cau hoi NEU RO so hieu van ban  -> G3 kiem duoc bang so sanh chuoi
    Tang 2: cau hoi KHONG neu van ban nao   -> G3 KHONG AP DUNG DUOC

Tang 2 khong phai de ra so chinh. No de ve RANH GIOI cua phuong phap:
kiem quy ket chi tat dinh duoc khi thuc the da duoc neu ro. Khi nguoi dung hoi
tu nhien, thuc the phai duoc SUY RA truoc -- va do la buoc khong tat dinh duoc.

Dap an vang KHONG phai do ai phan xu. No la mot khoa (so hieu, Dieu) co that
trong kho da dong bang, kiem duoc bang mot lenh:

    python build_tier2.py --review      # in ra tung cau + nguyen van Dieu vang
    python build_tier2.py --selfcheck   # kiem moi khoa vang co that
    python build_tier2.py               # ghi data/questions_tier2.jsonl
"""
import argparse, io, json, sys
from pathlib import Path

from build_corpus import canon_article

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

DATA = Path(__file__).parent / "data"

# (cau hoi, so hieu vang, Dieu vang, nhom, co nhap nhang khong)
#   nhap_nhang = True  -> nguoi that hoi cau nay co the dang muon mot van ban KHAC
#                         cung hop ly. Ghi lai de bao cao, khong giau.
Q = [
    # --- hon nhan & gia dinh ---
    ("Vợ chồng tôi muốn ly hôn nhưng chồng tôi không chịu ký, tôi có tự nộp đơn được không?",
     "52/2014/QH13", 51, "hon-nhan", False),
    ("Sau khi ly hôn thì cha mẹ có bắt buộc phải chu cấp nuôi con không?",
     "52/2014/QH13", 110, "hon-nhan", False),
    ("Tôi muốn đăng ký kết hôn thì làm ở đâu và cần thủ tục gì?",
     "60/2014/QH13", 18, "hon-nhan", False),

    # --- vay muon, lai suat ---
    ("Tôi cho người quen vay tiền thì được phép lấy lãi tối đa bao nhiêu?",
     "91/2015/QH13", 468, "dan-su", True),   # co the nham sang Luat cac TCTD
    ("Người vay tiền của tôi đến hạn thì phải trả những gì?",
     "91/2015/QH13", 466, "dan-su", False),

    # --- thua ke ---
    ("Bố tôi mất mà không để lại giấy tờ gì, vậy ai được hưởng tài sản?",
     "91/2015/QH13", 613, "thua-ke", False),
    ("Ông tôi ốm nặng, chỉ nói miệng để lại nhà cho tôi thì có được tính không?",
     "91/2015/QH13", 629, "thua-ke", False),
    ("Tài sản thừa kế được tính từ thời điểm nào?",
     "91/2015/QH13", 611, "thua-ke", False),

    # --- tai san chung ---
    ("Mảnh đất là của chung mấy anh em, muốn bán thì cần những ai đồng ý?",
     "91/2015/QH13", 218, "dan-su", True),   # co the nham sang Luat Dat dai
    ("Mấy anh em cùng đứng tên một tài sản thì ai được dùng thế nào?",
     "91/2015/QH13", 217, "dan-su", False),
    ("Người khác làm hỏng tài sản của tôi thì tôi có quyền đòi gì?",
     "91/2015/QH13", 170, "dan-su", False),

    # --- mua ban, bao hanh, tieu dung ---
    ("Tôi mua đồ còn trong thời gian bảo hành mà bị hỏng, bên bán phải làm gì?",
     "91/2015/QH13", 446, "tieu-dung", True),  # co the nham sang Luat BVQLNTD
    ("Hàng còn bảo hành mà hỏng gây thiệt hại cho tôi thì ai phải chịu?",
     "91/2015/QH13", 449, "tieu-dung", False),
    ("Cửa hàng bắt tôi ký hợp đồng in sẵn không cho sửa gì, như vậy có hợp lệ không?",
     "91/2015/QH13", 405, "tieu-dung", True),
    ("Có điều khoản nào mà công ty không được phép đưa vào hợp đồng với khách hàng không?",
     "19/2023/QH15", 25, "tieu-dung", False),
    ("Trước khi bán hàng thì doanh nghiệp bắt buộc phải cho khách biết những thông tin gì?",
     "19/2023/QH15", 21, "tieu-dung", False),
    ("Hợp đồng thuê tài sản được hiểu thế nào và bên thuê có nghĩa vụ gì?",
     "91/2015/QH13", 472, "dan-su", False),

    # --- dat dai ---
    ("Nhà nước lấy đất ở của gia đình tôi thì tôi được đền bù ra sao?",
     "31/2024/QH15", 98, "dat-dai", False),
    ("Phải có điều kiện gì thì mới được bồi thường khi bị thu hồi đất?",
     "31/2024/QH15", 95, "dat-dai", False),
    ("Những trường hợp nào thì bị Nhà nước thu hồi đất do vi phạm?",
     "31/2024/QH15", 81, "dat-dai", False),
    ("Ai là người có thẩm quyền cấp sổ đỏ?",
     "31/2024/QH15", 136, "dat-dai", False),

    # --- giao thong ---
    ("Bằng lái xe bị trừ điểm thì quy định cụ thể ra sao?",
     "36/2024/QH15", 58, "giao-thong", False),
    ("Tôi làm mất bằng lái xe thì xin cấp lại thế nào?",
     "36/2024/QH15", 62, "giao-thong", False),
    ("Khi lái xe thì phải giữ khoảng cách với xe phía trước như thế nào?",
     "36/2024/QH15", 12, "giao-thong", True),  # co the nham sang Luat Duong bo

    # --- giao duc ---
    ("Nhà trường được phép thu học phí theo quy định nào?",
     "43/2019/QH14", 99, "giao-duc", True),   # co the nham sang Luat GD nghe nghiep
    ("Con tôi đến tuổi nào thì bắt buộc phải đi học?",
     "43/2019/QH14", 14, "giao-duc", False),

    # --- kinh doanh / hop tac xa (nhom SME) ---
    ("Mấy người bạn tôi muốn lập hợp tác xã thì đăng ký ở đâu và cần gì?",
     "17/2023/QH15", 42, "kinh-doanh", False),
    ("Giấy đề nghị đăng ký thành lập hợp tác xã phải ghi những nội dung gì?",
     "17/2023/QH15", 43, "kinh-doanh", False),
    ("Hợp tác xã làm ăn thua lỗ đến mức phá sản thì xử lý thế nào?",
     "17/2023/QH15", 102, "kinh-doanh", True),  # co the nham sang Luat Pha san

    # --- y te ---
    ("Người mất năng lực hành vi dân sự đi khám bệnh thì ai quyết định thay?",
     "15/2023/QH15", 15, "y-te", False),
]


def load_corpus():
    p = DATA / "corpus.jsonl"
    if not p.exists():
        sys.exit("Chua co %s -- chay `python build_corpus.py` truoc." % p)
    # canon_article: kho luu dinh danh CHUOI ("7", "11b"), bang Q duoi day viet so.
    return {(a["doc_num"], canon_article(a["article"])): a
            for a in (json.loads(l) for l in open(p, encoding="utf-8"))}


def build(index):
    out = []
    for i, (q, doc, art, topic, amb) in enumerate(Q, 1):
        art = canon_article(art)
        p = index[(doc, art)]
        out.append({
            "qid": "t2-%02d" % i,
            "tier": 2,
            "question": q,                 # KHONG neu ten luat, KHONG neu so Dieu
            "gold_doc": doc,
            "gold_article": art,
            "gold_heading": p["heading_raw"],
            "gold_status": p["status_code"],
            "gold_doc_title": p["doc_title"],
            "topic": topic,
            "ambiguous": amb,              # co van ban khac cung hop ly khong
            "applicable_gates": ["G1", "G2", "G4"],   # G3 KHONG ap dung - xem docstring
        })
    return out


def selfcheck(index, rows):
    assert len(rows) == len(Q), "so cau hoi khong khop"
    assert len({r["qid"] for r in rows}) == len(rows), "qid trung"
    for r in rows:
        key = (r["gold_doc"], r["gold_article"])
        assert key in index, "dap an vang khong ton tai trong kho: %s" % (key,)
        assert len(index[key]["text"]) > 200, "Dieu vang qua ngan: %s" % (key,)
        # cau hoi Tang 2 KHONG duoc lo so hieu -> neu lo thi no thanh cau Tang 1
        assert r["gold_doc"] not in r["question"], "cau hoi lo so hieu: %s" % r["qid"]
        assert "Điều" not in r["question"], "cau hoi lo so Dieu: %s" % r["qid"]
        assert "G3" not in r["applicable_gates"], "G3 khong ap dung cho Tang 2"
    n_amb = sum(1 for r in rows if r["ambiguous"])
    n_chl = sum(1 for r in rows if r["gold_status"] == "CHL")
    print("selfcheck OK: %d cau | %d con hieu luc | %d cau co van ban khac cung hop ly"
          % (len(rows), n_chl, n_amb))


def review(index, rows):
    """In tung cau kem NGUYEN VAN Dieu vang de nguoi that soat lai trong ~30 phut."""
    for r in rows:
        p = index[(r["gold_doc"], r["gold_article"])]
        print("\n" + "=" * 78)
        print("[%s] %s%s" % (r["qid"], r["topic"], "  (NHAP NHANG)" if r["ambiguous"] else ""))
        print("HOI  : %s" % r["question"])
        print("VANG : %s  Dieu %s  [%s]" % (r["gold_doc"], r["gold_article"], r["gold_status"]))
        print("       %s" % r["gold_doc_title"])
        print("-" * 78)
        body = p["text"].strip()
        print(body[:900] + ("\n... (con %d ky tu)" % (len(body) - 900) if len(body) > 900 else ""))
    print("\n" + "=" * 78)
    print("Soat xong -> cau nao Dieu vang KHONG tra loi duoc cau hoi thi sua hoac bo.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--review", action="store_true", help="in ca nguyen van Dieu vang de soat tay")
    a = ap.parse_args()

    index = load_corpus()
    rows = build(index)
    selfcheck(index, rows)

    if a.review:
        review(index, rows)
        return
    if a.selfcheck:
        return

    with open(DATA / "questions_tier2.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("da ghi %s" % (DATA / "questions_tier2.jsonl"))


if __name__ == "__main__":
    main()
