# -*- coding: utf-8 -*-
"""Fixture cho retrieval.py - ham thuan, khong can GPU, khong can data/.

Chay:  python test_retrieval.py
"""
from __future__ import annotations

import unittest

from retrieval import (
    CONFIGS,
    E5_PASSAGE_PREFIX,
    E5_QUERY_PREFIX,
    dense_passage_text,
    dense_query_text,
    INDEXED_FIELDS,
    TOP_K,
    Retriever,
    evaluate,
    fuse,
    fuse_rrf,
    fuse_weighted,
    indexed_text,
    minmax,
    build_gold_index,
    parse_doc_id,
    parse_doc_id_naive,
    resolve_gold_index,
    select_config,
    tokenize_syllable,
    top_k,
)

# Kho thu phai DU LON: BM25Okapi cho IDF AM voi tu xuat hien o >1/2 so tai lieu,
# nen kho 4 passage lam chinh passage dung bi phat. Them passage don de IDF lanh manh.
PASSAGES = [
    {"doc_num": "91/2015/QH13", "doc_title": "Luật Nhà ở", "article": 3,
     "heading": "giải thích từ ngữ", "text": "Nhà ở là công trình xây dựng để ở."},
    {"doc_num": "91/2015/QH13", "doc_title": "Luật Nhà ở", "article": 7,
     "heading": "các hành vi bị nghiêm cấm", "text": "Nghiêm cấm lấn chiếm sở hữu chung."},
    {"doc_num": "01/2016/QH14", "doc_title": "Luật Đấu giá tài sản", "article": 3,
     "heading": "giải thích từ ngữ", "text": "Đấu giá tài sản là hình thức bán tài sản."},
    {"doc_num": "01/2016/QH14", "doc_title": "Luật Đấu giá tài sản", "article": 52,
     "heading": "đấu giá không thành", "text": "Cuộc đấu giá không thành khi hết hạn."},
] + [
    {"doc_num": f"{i:02d}/2020/QH14", "doc_title": f"Luật nền số {i}", "article": 1,
     "heading": f"phạm vi điều chỉnh {i}",
     "text": f"Văn bản nền số {i} quy định về lĩnh vực chuyên ngành riêng biệt."}
    for i in range(10, 30)
]


class ContractTests(unittest.TestCase):
    def test_grid_is_exactly_eight_and_sorted(self):
        self.assertEqual(8, len(CONFIGS))
        self.assertEqual(list(CONFIGS), sorted(CONFIGS), "phai tat dinh")
        self.assertEqual(5, TOP_K)

    def test_indexed_fields_match_the_contract(self):
        self.assertEqual(("doc_num", "doc_title", "heading", "text"), INDEXED_FIELDS)
        text = indexed_text(PASSAGES[0])
        for field in INDEXED_FIELDS:
            self.assertIn(str(PASSAGES[0][field]), text)


class E5PrefixTests(unittest.TestCase):
    """e5 la mo hinh BAT DOI XUNG. Thieu tien to, hoac dung nham ben, la loi IM LANG:
    cosine van ra so hop ly, chat luong tut, khong co gi bao."""

    def test_query_and_passage_use_different_prefixes(self):
        self.assertEqual("query: ", E5_QUERY_PREFIX)
        self.assertEqual("passage: ", E5_PASSAGE_PREFIX)
        self.assertNotEqual(E5_QUERY_PREFIX, E5_PASSAGE_PREFIX)

    def test_query_text_carries_the_query_prefix(self):
        out = dense_query_text("nhà ở là gì")
        self.assertTrue(out.startswith(E5_QUERY_PREFIX))
        self.assertFalse(out.startswith(E5_PASSAGE_PREFIX))

    def test_passage_text_carries_the_passage_prefix_and_all_indexed_fields(self):
        out = dense_passage_text(PASSAGES[0])
        self.assertTrue(out.startswith(E5_PASSAGE_PREFIX))
        for field in INDEXED_FIELDS:
            self.assertIn(str(PASSAGES[0][field]), out)

    def test_encoder_path_uses_these_helpers_not_inline_strings(self):
        """Chan viec quay lai noi chuoi truc tiep trong `encode_corpus`."""
        import inspect
        import retrieval
        src = inspect.getsource(retrieval.encode_corpus)
        self.assertIn("dense_passage_text", src)
        self.assertIn("dense_query_text", src)
        self.assertNotIn('"passage: "', src)
        self.assertNotIn('"query: "', src)


class DocIdTests(unittest.TestCase):
    def test_parses_id_from_the_question_text(self):
        q = 'Trong Luật Nhà ở (số 91/2015/QH13), quy định về "giải thích từ ngữ"...'
        self.assertEqual("91/2015/QH13", parse_doc_id(q))

    def test_returns_none_when_there_is_no_number(self):
        self.assertIsNone(parse_doc_id("Hiến pháp 2013 quy định gì về quyền con người?"))
        self.assertIsNone(parse_doc_id(""))

    def test_amending_law_title_does_not_hijack_the_id(self):
        """Bug that, do bo van ban la phat hien: tieu de LUAT SUA DOI chua so hieu
        cua luat BI SUA, nen khop dau tien tra ve nham van ban."""
        q = ('Trong Luật Sửa đổi, bổ sung một số điều của Bộ luật Hình sự số '
             '100/2015/QH13 (số 12/2017/QH14), quy định về "Hiệu lực thi hành"...')
        self.assertEqual("100/2015/QH13", parse_doc_id_naive(q), "ban ngay tho lay nham")
        self.assertEqual("12/2017/QH14", parse_doc_id(q), "ban da sua phai lay trong (so ...)")

    def test_falls_back_to_first_match_without_the_parenthesised_form(self):
        self.assertEqual("91/2015/QH13", parse_doc_id("91/2015/QH13 và 01/2016/QH14"))


class FusionTests(unittest.TestCase):
    def test_minmax_maps_to_unit_interval(self):
        out = minmax({0: 2.0, 1: 4.0, 2: 6.0})
        self.assertAlmostEqual(0.0, out[0])
        self.assertAlmostEqual(1.0, out[2])

    def test_minmax_handles_all_equal_without_dividing_by_zero(self):
        self.assertEqual({0: 1.0, 1: 1.0}, minmax({0: 3.0, 1: 3.0}))

    def test_rrf_rewards_agreement_between_the_two_rankers(self):
        agreed = fuse_rrf([[7, 1, 2], [7, 3, 4]])
        self.assertEqual(7, max(agreed, key=agreed.get))

    def test_weighted_alpha_shifts_the_winner(self):
        dense = {0: 1.0, 1: 0.0}
        sparse = {0: 0.0, 1: 1.0}
        self.assertEqual(0, max(fuse_weighted(dense, sparse, 0.9).items(), key=lambda x: x[1])[0])
        self.assertEqual(1, max(fuse_weighted(dense, sparse, 0.1).items(), key=lambda x: x[1])[0])

    def test_alpha_is_read_from_the_config_id(self):
        dense, sparse = {0: 1.0, 1: 0.0}, {0: 0.0, 1: 1.0}
        high = fuse("syllable+weighted_a70", dense, sparse)
        low = fuse("syllable+weighted_a30", dense, sparse)
        self.assertGreater(high[0], high[1])
        self.assertGreater(low[1], low[0])

    def test_weighted_fusion_is_invariant_to_the_input_scale(self):
        """BM25 va cosine o hai thang khac han nhau. Neu cong RAW thi alpha vo nghia:
        nhan BM25 len 100 lan se lat ket qua. Min-max trong tung truy van chan dieu do."""
        dense = {0: 0.91, 1: 0.88, 2: 0.10}          # cosine, dai hep
        sparse = {0: 3.1, 1: 27.4, 2: 0.0}           # BM25, dai rong
        scaled = {i: v * 100 for i, v in sparse.items()}
        for alpha in (0.3, 0.5, 0.7):
            base = top_k(fuse_weighted(dense, sparse, alpha), 3)
            self.assertEqual(base, top_k(fuse_weighted(dense, scaled, alpha), 3),
                             f"alpha={alpha} bi thang do cua BM25 keo di")

    def test_weighted_fusion_would_break_without_normalisation(self):
        """Chung minh phep kiem tren KHONG phai tautology: cong raw thi that su lat."""
        dense = {0: 0.91, 1: 0.88}
        sparse = {0: 3.1, 1: 27.4}
        raw = lambda d, s, a: {i: a * d[i] + (1 - a) * s[i] for i in d}   # noqa: E731
        self.assertNotEqual(top_k(raw(dense, sparse, 0.5), 2),
                            top_k(fuse_weighted(dense, sparse, 0.5), 2))

    def test_top_k_breaks_ties_deterministically(self):
        self.assertEqual([1, 2, 3], top_k({3: 1.0, 2: 1.0, 1: 1.0}, 3),
                         "hoa diem -> chi so tang dan")


class MetricTests(unittest.TestCase):
    def _hit(self, ranked, gold, gold_doc="91/2015/QH13", stratum="exact", collisions=None):
        return {"qid": "q", "ranked": ranked, "gold_index": gold, "gold_doc": gold_doc,
                "stratum": stratum, "collision_docs": collisions or []}

    def test_recall_and_mrr(self):
        m = evaluate([self._hit([0, 1, 2], 0), self._hit([1, 2, 0], 0),
                      self._hit([1, 2, 3], 0)], PASSAGES)
        self.assertAlmostEqual(1 / 3, m["R@1"])
        self.assertAlmostEqual(2 / 3, m["R@5"])
        self.assertAlmostEqual((1 + 1 / 3 + 0) / 3, m["MRR"])

    def test_missing_gold_contributes_nothing_to_mrr(self):
        self.assertAlmostEqual(0.0, evaluate([self._hit([1, 2], 0)], PASSAGES)["MRR"])

    def test_wrong_document_exposure_counts_foreign_passages(self):
        # top-5 gia lap chi co 2 phan tu; mau so van la n*TOP_K theo hop dong.
        m = evaluate([self._hit([0, 2], 0)], PASSAGES)
        self.assertAlmostEqual(1 / TOP_K, m["wrong_doc_exposure@5"])

    def test_collision_exposure_is_none_without_collision_questions(self):
        self.assertIsNone(evaluate([self._hit([0], 0)], PASSAGES)["collision_doc_exposure@5"])

    def test_collision_exposure_fires_only_on_collision_documents(self):
        hit = self._hit([0, 2], 0, collisions=["01/2016/QH14"])
        self.assertAlmostEqual(1.0, evaluate([hit], PASSAGES)["collision_doc_exposure@5"])
        miss = self._hit([0, 1], 0, collisions=["77/2077/QH77"])
        self.assertAlmostEqual(0.0, evaluate([miss], PASSAGES)["collision_doc_exposure@5"])


class RetrieverTests(unittest.TestCase):
    """BM25 that (rank_bm25), khong dense - chay duoc khong can GPU."""

    @classmethod
    def setUpClass(cls):
        cls.r = Retriever(PASSAGES, "syllable", quiet=True)

    def test_r0_searches_the_whole_corpus(self):
        ranked, fail = self.r.search("đấu giá tài sản là gì", "syllable+rrf_k60", mode="R0")
        self.assertFalse(fail)
        self.assertEqual(2, ranked[0], "passage dau gia phai dung dau")

    def test_r0_can_return_passages_from_any_document(self):
        """Tinh chat CAU TRUC, khong phu thuoc vao rank_bm25 xep ai truoc."""
        ranked, _ = self.r.search("đấu giá tài sản là gì", "syllable+rrf_k60", mode="R0")
        self.assertTrue(any(PASSAGES[i]["doc_num"] == "01/2016/QH14" for i in ranked))

    def test_r1_restricts_to_the_document_named_in_the_question(self):
        q = "Trong Luật Nhà ở (số 91/2015/QH13), quy định về đấu giá tài sản?"
        ranked, fail = self.r.search(q, "syllable+rrf_k60", mode="R1")
        self.assertFalse(fail)
        self.assertTrue(all(PASSAGES[i]["doc_num"] == "91/2015/QH13" for i in ranked),
                        "R1 khong duoc tra ve passage ngoai van ban da neu")

    def test_r1_falls_back_to_r0_and_flags_when_no_id(self):
        ranked, fail = self.r.search("đấu giá tài sản là gì", "syllable+rrf_k60", mode="R1")
        self.assertTrue(fail, "khong parse duoc id -> phai ghi id_parse_fail")
        self.assertEqual(2, ranked[0])

    def test_r1_falls_back_when_the_id_is_not_in_the_corpus(self):
        _, fail = self.r.search("Trong văn bản số 99/2099/QH99, quy định gì?",
                                "syllable+rrf_k60", mode="R1")
        self.assertTrue(fail)

    def test_doc_number_in_the_query_can_match_because_it_is_indexed(self):
        ranked, _ = self.r.search("01/2016/QH14", "syllable+rrf_k60", mode="R0")
        self.assertIn(PASSAGES[ranked[0]]["doc_num"], {"01/2016/QH14"})


class SelectionRuleTests(unittest.TestCase):
    """Luat chon phai la ham thuan cua ket qua - khong duoc doi sau khi thay so."""

    def _results(self, table):
        return {f"{c}|R0": {"overall": {"R@5": r, "MRR": m, "latency_ms_per_query": l}}
                for c, (r, m, l) in table.items()}

    def test_highest_recall_wins(self):
        self.assertEqual("b", select_config(self._results(
            {"a": (0.5, 0.9, 1), "b": (0.7, 0.1, 9)})))

    def test_mrr_breaks_a_recall_tie(self):
        self.assertEqual("a", select_config(self._results(
            {"a": (0.7, 0.9, 9), "b": (0.7, 0.1, 1)})))

    def test_latency_breaks_a_recall_and_mrr_tie(self):
        self.assertEqual("b", select_config(self._results(
            {"a": (0.7, 0.5, 9), "b": (0.7, 0.5, 1)})))

    def test_config_id_is_the_final_deterministic_tiebreak(self):
        self.assertEqual("a", select_config(self._results(
            {"b": (0.7, 0.5, 1), "a": (0.7, 0.5, 1)})))


class GoldResolutionTests(unittest.TestCase):
    """Tra cuu dap an vang phai FAIL-CLOSED: hong toan ven du lieu KHONG duoc
    tut xuong thanh mot lan truy hoi truot binh thuong."""

    SUFFIXED = [
        {"doc_num": "131/2025/QH15", "article": "11", "heading": "sở hữu trí tuệ",
         "doc_title": "Luật A", "text": "..."},
        {"doc_num": "131/2025/QH15", "article": "11b", "heading": "chuyển đổi số",
         "doc_title": "Luật A", "text": "..."},
    ]

    def _q(self, doc, art):
        return {"qid": "q1", "gold_doc": doc, "gold_article": art}

    def test_suffixed_article_resolves_to_its_own_passage(self):
        idx = build_gold_index(self.SUFFIXED)
        self.assertEqual(1, resolve_gold_index(idx, self._q("131/2025/QH15", "11b")))
        self.assertEqual(0, resolve_gold_index(idx, self._q("131/2025/QH15", "11")),
                         "Dieu 11 va Dieu 11b la HAI Dieu khac nhau")

    def test_missing_gold_key_aborts_instead_of_scoring_a_miss(self):
        idx = build_gold_index(self.SUFFIXED)
        with self.assertRaises(AssertionError):
            resolve_gold_index(idx, self._q("131/2025/QH15", "99"))

    def test_duplicate_gold_key_aborts_instead_of_last_row_winning(self):
        dup = self.SUFFIXED + [dict(self.SUFFIXED[1], heading="ban sao trung khoa")]
        idx = build_gold_index(dup)
        self.assertEqual([1, 2], idx[("131/2025/QH15", "11b")], "phai giu CA HAI dong")
        with self.assertRaises(AssertionError):
            resolve_gold_index(idx, self._q("131/2025/QH15", "11b"))

    def test_unparseable_article_aborts_on_both_sides(self):
        with self.assertRaises(AssertionError):
            build_gold_index([dict(self.SUFFIXED[0], article="3.9")])
        with self.assertRaises(AssertionError):
            resolve_gold_index(build_gold_index(self.SUFFIXED),
                               self._q("131/2025/QH15", "Điều 11"))


class TokenizerTests(unittest.TestCase):
    def test_syllable_lowercases_and_strips_punctuation(self):
        self.assertEqual(["nhà", "ở", "là", "gì"], tokenize_syllable("Nhà ở, là gì?"))

    def test_word_tokenizer_joins_compounds(self):
        """underthesea ghep `cong trinh` nhung KHONG ghep `nha o` - kiem cai no that su lam."""
        from retrieval import tokenize_word
        tokens = tokenize_word("Nhà ở là công trình")
        self.assertIn("công_trình", tokens)
        self.assertNotEqual(tokenize_syllable("Nhà ở là công trình"), tokens,
                            "tach tu phai khac tach am tiet")


if __name__ == "__main__":
    unittest.main(verbosity=2)
