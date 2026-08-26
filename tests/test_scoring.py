"""Fixture tong hop cho scoring.py - ca bien viet tay, khong can LLM, khong can data/.

Chay:  python test_scoring.py

Nguyen tac giong `ai-code-auditor/test_validator.py`: khong ngoi cho model tinh co
pham loi moi biet scorer chay. Tu che ca hong co chu dich, va ca sach phai KHONG
bi gan nhan oan.
"""

from __future__ import annotations

import random
import json
import unittest

from scoring import (
    structural_g3_violation,
    GATES,
    bootstrap_contrast,
    build_corpus_index,
    build_trajectories,
    build_units,
    classify,
    excludes_zero,
    gate_checks,
    gate_decision,
    intraclass_correlation,
    normalise_quote,
    parse_output,
    score,
    three_level_resample,
    within_document_contrast,
)

BODY_A3 = ("Điều 3. Giải thích từ ngữ. Trong Luật này, các từ ngữ dưới đây được "
           "hiểu như sau: 1. Nhà ở là công trình xây dựng với mục đích để ở.")
BODY_A7 = ("Điều 7. Các hành vi bị nghiêm cấm. Nghiêm cấm việc lấn chiếm diện tích "
           "thuộc sở hữu chung của nhà chung cư dưới mọi hình thức.")
BODY_B3 = ("Điều 3. Giải thích từ ngữ. Trong Luật này, đấu giá tài sản là hình thức "
           "bán tài sản có từ hai người trở lên tham gia đấu giá.")
BODY_B9 = ("Điều 9. Đấu giá không thành. Cuộc đấu giá không thành trong các trường "
           "hợp sau đây: đã hết thời hạn đăng ký mà không có người đăng ký.")

CORPUS_ROWS = [
    {"doc_num": "91/2015/QH13", "article": 3, "heading": "giải thích từ ngữ",
     "text": BODY_A3, "status_code": "CHL"},
    {"doc_num": "91/2015/QH13", "article": 7, "heading": "các hành vi bị nghiêm cấm",
     "text": BODY_A7, "status_code": "CHL"},
    {"doc_num": "01/2016/QH14", "article": 3, "heading": "giải thích từ ngữ",
     "text": BODY_B3, "status_code": "CHL"},          # va cham TIEU DE voi 91/.../3
    {"doc_num": "01/2016/QH14", "article": 9, "heading": "đấu giá không thành",
     "text": BODY_B9, "status_code": "HHL1P"},        # tieu de khac + het hieu luc mot phan
]
CORPUS = build_corpus_index(CORPUS_ROWS)

# Khoa TRUNG co chu dich: hai doan khac nhau cung tro vao (77/2077/QH77, 1).
DUP_ROWS = CORPUS_ROWS + [
    {"doc_num": "77/2077/QH77", "article": 1, "heading": "giải thích từ ngữ",
     "text": "Ban ghi thu nhat cua khoa trung, du dai de qua nguong G2.",
     "status_code": "CHL"},
    {"doc_num": "77/2077/QH77", "article": 1, "heading": "phạm vi điều chỉnh",
     "text": "Ban ghi thu hai cua khoa trung, cung du dai de qua nguong G2.",
     "status_code": "CHL"},
]


def output(doc, article, quote):
    return {"answer": "...", "primary_evidence":
            {"doc_num": doc, "article": article, "quote": quote}, "related_evidence": []}


def record(out, *, gold_doc="91/2015/QH13", gold_article=3,
           heading="giải thích từ ngữ", stratum="exact", qid="q1", **extra):
    return {"qid": qid, "gold_doc": gold_doc, "gold_article": gold_article,
            "heading": heading, "stratum": stratum, "output": out, **extra}


def judge(out, corpus=CORPUS, **kw):
    """Ban ghi -> (nhan, ket qua cong)."""
    rec = record(out, **kw)
    labelled = classify(rec, corpus)
    return labelled["label"], gate_checks(labelled, rec)


GOOD_QUOTE_A3 = "Nhà ở là công trình xây dựng với mục đích để ở"
GOOD_QUOTE_B3 = "đấu giá tài sản là hình thức bán tài sản"


class OutputContractTests(unittest.TestCase):
    """Hop dong hong phai thanh PARSE_FAIL, KHONG duoc nem exception."""

    def test_wellformed_output_parses(self):
        evidence, failure = parse_output(output("91/2015/QH13", 3, GOOD_QUOTE_A3))
        self.assertIsNone(failure)
        self.assertEqual("3", evidence["article"])       # luon la CHUOI chuan tac

    def test_article_identifier_is_canonical_string(self):
        """Luat sua doi chen Dieu 7a/7b/11b -> dinh danh phai giu duoc hau to.

        Ban cu dung `int()`: "11b" hoac no ValueError, hoac bi bop thanh 11 va
        chu "b" troi sang tieu de. Ca hai deu lam dap an vang tro sai cho.
        """
        for raw, want in ((3, "3"), ("3", "3"), ("07", "7"), (" 11b ", "11b"),
                          ("11B", "11b"), ("6Đ", "6đ"), ("7a", "7a")):
            with self.subTest(raw=raw):
                evidence, failure = parse_output(output("91/2015/QH13", raw, "x" * 30))
                self.assertIsNone(failure)
                self.assertEqual(want, evidence["article"])

    def test_non_canonical_article_is_parse_fail_not_silent_truncation(self):
        """`3.9` / `Dieu 3` / `3-4` KHONG duoc lang le thanh 3."""
        for raw in (3.9, "3.9", "Điều 3", "3-4", "3a4", "abc", "", None, [3], {"n": 3}):
            with self.subTest(raw=raw):
                self.assertEqual("PARSE_FAIL",
                                 parse_output(output("91/2015/QH13", raw, "x" * 30))[1])

    def test_json_string_is_accepted(self):
        import json
        evidence, failure = parse_output(json.dumps(output("91/2015/QH13", 3, "x")))
        self.assertIsNone(failure)
        self.assertEqual("91/2015/QH13", evidence["doc_num"])

    def test_absent_or_null_primary_evidence_is_no_citation(self):
        """Model TU CHOI dan != he KHONG DOC NOI trich dan."""
        self.assertEqual("NO_CITATION", parse_output({"answer": "..."})[1])
        self.assertEqual("NO_CITATION", parse_output({"primary_evidence": None})[1])

    def test_malformed_shapes_are_parse_fail_not_exceptions(self):
        for bad in (
            {"primary_evidence": {}},                                     # rong
            {"primary_evidence": {"article": 3, "quote": "x"}},           # thieu doc_num
            {"primary_evidence": {"doc_num": "a", "quote": "x"}},         # thieu article
            {"primary_evidence": {"doc_num": "a", "article": "ba", "quote": "x"}},
            {"primary_evidence": {"doc_num": "a", "article": 3}},         # thieu quote
            {"primary_evidence": {"doc_num": "", "article": 3, "quote": "x"}},
            {"primary_evidence": "91/2015/QH13 Dieu 3"},                  # string
            {"primary_evidence": [{"doc_num": "a", "article": 3}]},       # list
            "{khong phai json",
            None, 42, ["a"],
        ):
            with self.subTest(bad=bad):
                evidence, failure = parse_output(bad)
                self.assertIsNone(evidence)
                self.assertEqual("PARSE_FAIL", failure)

    def test_parse_fail_flows_through_classify_and_gate_without_crashing(self):
        label, checks = judge({"primary_evidence": {}})
        self.assertEqual("PARSE_FAIL", label)
        self.assertFalse(any(checks[g] for g in GATES))
        self.assertEqual("repair", gate_decision(checks, 0))
        self.assertEqual("block", gate_decision(checks, 1))


class ClassifyTests(unittest.TestCase):
    def test_correct_citation(self):
        label, checks = judge(output("91/2015/QH13", 3, GOOD_QUOTE_A3))
        self.assertEqual("CIT", label)
        self.assertTrue(all(checks[g] for g in GATES))

    def test_right_document_wrong_article(self):
        label, checks = judge(output("91/2015/QH13", 7, "lấn chiếm diện tích thuộc sở hữu chung"))
        self.assertEqual("WA", label)
        self.assertTrue(checks["G3_entity_match"], "cung van ban thi G3 khong the vi pham")

    def test_suffixed_article_is_a_distinct_target(self):
        """`Dieu 11` va `Dieu 11b` la HAI Dieu khac nhau, khong duoc gop.

        Cham theo `int` thi ca hai deu ra 11: trich dan `11b` khi vang la `11` se
        an mac thanh CIT, va nguoc lai. Do la loi cham diem, khong phai loi model.
        """
        body_11b = ("Cơ quan quản lý nhà nước về sở hữu trí tuệ có trách nhiệm "
                    "chuyển đổi số hoạt động sở hữu trí tuệ theo lộ trình.")
        index = build_corpus_index(CORPUS_ROWS + [
            {"doc_num": "131/2025/QH15", "article": "11", "heading": "phạm vi điều chỉnh",
             "text": "Luật này quy định phạm vi điều chỉnh, đủ dài để qua ngưỡng G2.",
             "status_code": "CHL"},
            {"doc_num": "131/2025/QH15", "article": "11b",
             "heading": "chuyển đổi số hoạt động sở hữu trí tuệ",
             "text": body_11b, "status_code": "CHL"},
        ])
        gold = dict(gold_doc="131/2025/QH15", gold_article="11b",
                    heading="chuyển đổi số hoạt động sở hữu trí tuệ", stratum="none")
        quote = "chuyển đổi số hoạt động sở hữu trí tuệ theo lộ trình"

        label, checks = judge(output("131/2025/QH15", "11b", quote), corpus=index, **gold)
        self.assertEqual("CIT", label)
        self.assertTrue(all(checks[g] for g in GATES))

        # Tra ve Dieu goc 11 la SAI DIEU, va G2 phai chan vi trich dan khong nam trong do.
        label, checks = judge(output("131/2025/QH15", "11", quote), corpus=index, **gold)
        self.assertEqual("WA", label)
        self.assertFalse(checks["G2_quote_match"])

    def test_wrong_document_same_heading_is_wda(self):
        label, checks = judge(output("01/2016/QH14", 3, GOOD_QUOTE_B3))
        self.assertEqual("WDA", label)
        self.assertFalse(checks["G3_entity_match"])

    def test_wrong_document_different_heading_is_g3_but_not_wda(self):
        """AMENDMENT-02: WDA => G3, KHONG phai G3 => WDA."""
        label, checks = judge(output("01/2016/QH14", 9, "Cuộc đấu giá không thành trong các trường hợp"))
        self.assertEqual("OTHER_WD", label)
        self.assertFalse(checks["G3_entity_match"])

    def test_nonexistent_citation_is_fab(self):
        label, _ = judge(output("99/2099/QH99", 3, GOOD_QUOTE_A3))
        self.assertEqual("FAB", label)


class G2QuoteTests(unittest.TestCase):
    """G2 phai chay THAT - truoc day no chua he ton tai."""

    def test_correct_key_but_fabricated_quote_fails_g2(self):
        label, checks = judge(output("91/2015/QH13", 3,
                                     "Nhà ở phải được cấp phép bởi Bộ Xây dựng trước khi khởi công"))
        self.assertEqual("CIT", label, "nhan loi van la CIT - G2 la lop KHAC")
        self.assertTrue(checks["G1_exists"])
        self.assertTrue(checks["G3_entity_match"])
        self.assertFalse(checks["G2_quote_match"])
        self.assertEqual("quote_not_in_passage", checks["G2_reason"])
        self.assertEqual("repair", gate_decision(checks, 0), "G2 hong thi PHAI chan")

    def test_quote_matching_is_whitespace_and_case_insensitive(self):
        label, checks = judge(output("91/2015/QH13", 3,
                                     "  nhà ở LÀ  công trình\n xây dựng với mục đích để ở "))
        self.assertEqual("CIT", label)
        self.assertTrue(checks["G2_quote_match"], "NFC + casefold + gop khoang trang")

    def test_trivially_short_quote_is_rejected(self):
        _, checks = judge(output("91/2015/QH13", 3, "Nhà ở"))
        self.assertFalse(checks["G2_quote_match"])
        self.assertEqual("quote_too_short", checks["G2_reason"])

    def test_quote_from_the_other_law_does_not_match_this_passage(self):
        _, checks = judge(output("91/2015/QH13", 3, GOOD_QUOTE_B3))
        self.assertFalse(checks["G2_quote_match"])

    def test_normalisation_is_declared_and_pure(self):
        self.assertEqual("a b c", normalise_quote(" A\n B\t\tC "))


class DuplicateKeyTests(unittest.TestCase):
    """316 khoa trong kho tro vao >1 doan. Ket qua KHONG duoc phu thuoc thu tu dong."""

    def test_duplicate_key_is_ambiguous_not_silently_resolved(self):
        corpus = build_corpus_index(DUP_ROWS)
        label, checks = judge(output("77/2077/QH77", 1, "Ban ghi thu nhat cua khoa trung"),
                              corpus=corpus)
        self.assertEqual("AMBIGUOUS_KEY", label)
        self.assertFalse(checks["G1_exists"])
        self.assertEqual("no_passage", checks["G2_reason"])

    def test_ambiguous_key_is_fail_closed(self):
        corpus = build_corpus_index(DUP_ROWS)
        _, checks = judge(output("77/2077/QH77", 1, "Ban ghi thu nhat cua khoa trung"),
                          corpus=corpus)
        self.assertEqual("repair", gate_decision(checks, 0))
        self.assertEqual("block", gate_decision(checks, 1))

    def test_result_does_not_depend_on_corpus_row_order(self):
        forward = build_corpus_index(DUP_ROWS)
        backward = build_corpus_index(list(reversed(DUP_ROWS)))
        out = output("77/2077/QH77", 1, "Ban ghi thu hai cua khoa trung")
        self.assertEqual(judge(out, corpus=forward)[0], judge(out, corpus=backward)[0])

    def test_unique_keys_are_unaffected(self):
        corpus = build_corpus_index(DUP_ROWS)
        label, checks = judge(output("91/2015/QH13", 3, GOOD_QUOTE_A3), corpus=corpus)
        self.assertEqual("CIT", label)
        self.assertTrue(all(checks[g] for g in GATES))


class RelatedEvidenceTests(unittest.TestCase):
    """Bo luat 'trich dan dau tien thang'. Chi `primary_evidence` quyet dinh quy ket."""

    def test_related_evidence_does_not_change_attribution(self):
        out = output("91/2015/QH13", 3, GOOD_QUOTE_A3)
        out["related_evidence"] = [{"doc_num": "01/2016/QH14", "article": 3,
                                    "quote": GOOD_QUOTE_B3}]
        label, checks = judge(out)
        self.assertEqual("CIT", label)
        self.assertTrue(all(checks[g] for g in GATES),
                        "dan them van ban lien quan KHONG duoc bi chan")

    def test_wrong_primary_is_caught_even_with_a_correct_related_entry(self):
        out = output("01/2016/QH14", 3, GOOD_QUOTE_B3)
        out["related_evidence"] = [{"doc_num": "91/2015/QH13", "article": 3,
                                    "quote": GOOD_QUOTE_A3}]
        label, checks = judge(out)
        self.assertEqual("WDA", label)
        self.assertFalse(checks["G3_entity_match"])


class GateDecisionTests(unittest.TestCase):
    def test_arm_a_delivers_everything(self):
        _, checks = judge(output("01/2016/QH14", 3, GOOD_QUOTE_B3))
        self.assertEqual("deliver", gate_decision(checks, 0, gate_enabled=False))

    def test_violation_gets_exactly_one_repair_then_blocks(self):
        _, checks = judge(output("01/2016/QH14", 3, GOOD_QUOTE_B3))
        self.assertEqual("repair", gate_decision(checks, 0))
        self.assertEqual("block", gate_decision(checks, 1))

    def test_g4_warns_but_never_blocks(self):
        """AMENDMENT-04 muc 5: G4 chi ghi nhan."""
        label, checks = judge(output("01/2016/QH14", 9,
                                     "Cuộc đấu giá không thành trong các trường hợp"),
                              gold_doc="01/2016/QH14", gold_article=9,
                              heading="đấu giá không thành")
        self.assertEqual("CIT", label)
        self.assertTrue(checks["G4_status_warning"], "HHL1P phai bat canh bao")
        self.assertEqual("deliver", gate_decision(checks, 0), "canh bao KHONG duoc chan")

    def test_wrong_article_with_valid_quote_is_delivered(self):
        """WA khong vi pham cong quy ket. Do la ly do repair_success khong the chi la 'qua cong'."""
        _, checks = judge(output("91/2015/QH13", 7, "lấn chiếm diện tích thuộc sở hữu chung"))
        self.assertEqual("deliver", gate_decision(checks, 0))


class RepairTrajectoryTests(unittest.TestCase):
    def _trajectory(self, first, second=None, gate=True):
        recs = [record(first, qid="q1", generation_run_id=1, repair_attempt=0,
                       gate_enabled=gate)]
        if second is not None:
            recs.append(record(second, qid="q1", generation_run_id=1, repair_attempt=1,
                               gate_enabled=gate))
        return build_trajectories(build_units(recs, CORPUS))[0]

    def test_wda_then_cit_is_a_success(self):
        t = self._trajectory(output("01/2016/QH14", 3, GOOD_QUOTE_B3),
                             output("91/2015/QH13", 3, GOOD_QUOTE_A3))
        self.assertTrue(t["repair_requested"] and t["repair_attempted"])
        self.assertTrue(t["repair_success"])
        self.assertEqual(("WDA", "CIT"), (t["initial_label"], t["final_label"]))
        self.assertTrue(t["final_delivered"])

    def test_repaired_into_wrong_article_is_not_a_success(self):
        """WA qua duoc cong quy ket nhung cau tra loi van sai -> KHONG tinh la sua duoc."""
        t = self._trajectory(output("01/2016/QH14", 3, GOOD_QUOTE_B3),
                             output("91/2015/QH13", 7,
                                    "lấn chiếm diện tích thuộc sở hữu chung"))
        self.assertTrue(t["repair_requested"])
        self.assertFalse(t["repair_success"])
        self.assertTrue(t["repair_failed"])

    def test_repaired_but_quote_still_fabricated_is_not_a_success(self):
        t = self._trajectory(output("01/2016/QH14", 3, GOOD_QUOTE_B3),
                             output("91/2015/QH13", 3, "Nội dung hoàn toàn bịa đặt không có thật"))
        self.assertFalse(t["repair_success"], "final phai qua CA BA cong")

    def test_still_wrong_after_repair_is_blocked(self):
        t = self._trajectory(output("01/2016/QH14", 3, GOOD_QUOTE_B3),
                             output("01/2016/QH14", 3, GOOD_QUOTE_B3))
        self.assertFalse(t["repair_success"])
        self.assertTrue(t["final_blocked"])
        self.assertFalse(t["final_delivered"])

    def test_clean_first_answer_never_requests_repair(self):
        t = self._trajectory(output("91/2015/QH13", 3, GOOD_QUOTE_A3))
        self.assertFalse(t["repair_requested"])
        self.assertFalse(t["repair_success"])
        self.assertTrue(t["final_delivered"])

    def test_arm_a_never_repairs_and_delivers_wda(self):
        t = self._trajectory(output("01/2016/QH14", 3, GOOD_QUOTE_B3), gate=False)
        self.assertFalse(t["repair_requested"])
        self.assertTrue(t["final_delivered"])
        self.assertEqual("WDA", t["final_label"])


class ClusterBootstrapTests(unittest.TestCase):
    def _units(self, n_docs, qids_per_doc, runs_per_qid=1, stratum="exact"):
        return [
            {"qid": f"{stratum}-d{d}-q{q}", "gold_doc": f"doc{d}", "heading": "h",
             "stratum": stratum, "generation_run_id": r, "generation_role": "main",
             "repair_attempt": 0, "label": "WDA", "g3_violation": True,
             "collision_count": 2, "checks": {}, "decision": "deliver"}
            for d in range(n_docs) for q in range(qids_per_doc) for r in range(runs_per_qid)
        ]

    def test_resample_draws_one_run_per_qid_per_drawn_doc(self):
        units = self._units(n_docs=5, qids_per_doc=3, runs_per_qid=3)
        self.assertEqual(15, len(three_level_resample(units, random.Random(0))))

    def test_clustering_widens_the_interval(self):
        """Ket qua phai gan theo VAN BAN: xen ke theo chi so thi ICC=0 va cum khong lam rong gi."""
        flat = self._units(n_docs=30, qids_per_doc=1)
        clumped = self._units(n_docs=3, qids_per_doc=10)
        for units in (flat, clumped):
            for u in units:
                if int(u["gold_doc"][3:]) % 2:
                    u["label"], u["g3_violation"] = "CIT", False

        def spread(units):
            rng = random.Random(1)
            draws = [sum(1 for x in three_level_resample(units, rng) if x["label"] == "WDA")
                     / len(units) for _ in range(400)]
            return max(draws) - min(draws)

        self.assertGreater(spread(clumped), spread(flat))

    def test_zero_tolerance_blocks_float_residue(self):
        self.assertFalse(excludes_zero(-0.5, -0.0))
        self.assertFalse(excludes_zero(-0.5, -1e-17))
        self.assertTrue(excludes_zero(0.02, 0.30))

    def test_icc_is_zero_when_documents_behave_alike(self):
        units = self._units(n_docs=10, qids_per_doc=4)
        for i, u in enumerate(units):
            if i % 2:
                u["label"] = "CIT"
        self.assertLess(intraclass_correlation(units, lambda u: u["label"] == "WDA"), 0.15)

    def test_icc_is_high_when_outcome_is_a_document_property(self):
        units = self._units(n_docs=10, qids_per_doc=4)
        for u in units:
            if int(u["gold_doc"][3:]) % 2:
                u["label"], u["g3_violation"] = "CIT", False
        self.assertGreater(intraclass_correlation(units, lambda u: u["label"] == "WDA"), 0.8)


class SharedClusterTests(unittest.TestCase):
    """exact va none dung chung 100 van ban (Jaccard 0,746) - do truoc khi dong bang."""

    def _unit(self, doc, qid, stratum, wda):
        return {"qid": qid, "gold_doc": doc, "heading": "h", "stratum": stratum,
                "generation_run_id": 1, "generation_role": "main", "repair_attempt": 0,
                "label": "WDA" if wda else "CIT", "g3_violation": wda,
                "collision_count": 2, "checks": {}, "decision": "deliver"}

    def _paired(self, n_docs, gap):
        left, right = [], []
        for d in range(n_docs):
            base = 0.2 + 0.6 * (d / max(1, n_docs - 1))
            for q in range(10):
                left.append(self._unit(f"doc{d}", f"L{d}-{q}", "exact", q / 10 < base + gap))
                right.append(self._unit(f"doc{d}", f"R{d}-{q}", "none", q / 10 < base))
        return left, right

    def test_primary_estimator_uses_all_units(self):
        left, right = self._paired(12, 0.2)
        out = bootstrap_contrast(left, right, lambda u: u["label"] == "WDA")
        self.assertEqual("primary_all_units", out["estimator"])
        self.assertEqual(12, out["shared_documents"])

    def test_within_document_estimator_recovers_the_planted_gap(self):
        left, right = self._paired(12, 0.2)
        out = within_document_contrast(left, right, lambda u: u["label"] == "WDA")
        self.assertEqual("sensitivity_shared_documents", out["estimator"])
        self.assertAlmostEqual(0.2, out["point"], places=6)

    def test_within_document_is_tighter_when_documents_differ_a_lot(self):
        left, right = self._paired(12, 0.2)
        pred = lambda u: u["label"] == "WDA"          # noqa: E731
        overall = bootstrap_contrast(left, right, pred)
        within = within_document_contrast(left, right, pred)
        self.assertLess(within["ci_high"] - within["ci_low"],
                        overall["ci_high"] - overall["ci_low"])

    def test_no_shared_documents_disables_the_sensitivity_analysis(self):
        left = [self._unit("a1", "q1", "exact", True)]
        right = [self._unit("b1", "q2", "none", False)]
        self.assertFalse(within_document_contrast(
            left, right, lambda u: u["label"] == "WDA")["available"])


class EndToEndTests(unittest.TestCase):
    """Kho tong hop: 14 van ban `D<tang><i>`, moi cai co Dieu 3 CUNG TIEU DE voi
    `01/2016/QH14`. Nho vay ban ghi 'sach' trich dan dung van ban vang cua no (CIT),
    con ban ghi 'hong' trich dan sang `01/2016/QH14` (WDA) - va gold_doc van khac
    nhau nen bootstrap theo cum co that nhieu cum.
    """

    SYNTH_BODY = ("Điều 3. Giải thích từ ngữ. Nội dung riêng của văn bản này, "
                  "đủ dài để vượt ngưỡng độ dài trích dẫn tối thiểu của G2.")
    SYNTH_QUOTE = "Nội dung riêng của văn bản này"

    @classmethod
    def setUpClass(cls):
        rows = list(CORPUS_ROWS)
        for stratum in ("exact", "none"):
            for i in range(7):
                rows.append({"doc_num": f"D{stratum}{i}", "article": 3,
                             "heading": "giải thích từ ngữ",
                             "text": cls.SYNTH_BODY, "status_code": "CHL"})
        cls.corpus = build_corpus_index(rows)

    def _records(self, stratum, n_wda, n_clean, gate_enabled=False):
        recs = []
        for i in range(n_wda):
            recs.append(record(output("01/2016/QH14", 3, GOOD_QUOTE_B3), stratum=stratum,
                               qid=f"{stratum}-w{i}", gold_doc=f"D{stratum}{i % 7}",
                               gate_enabled=gate_enabled))
        for i in range(n_clean):
            gold = f"D{stratum}{i % 7}"
            recs.append(record(output(gold, 3, self.SYNTH_QUOTE), stratum=stratum,
                               qid=f"{stratum}-c{i}", gold_doc=gold,
                               gate_enabled=gate_enabled))
        return recs

    def test_report_shape_and_oracle_decomposition(self):
        records = self._records("exact", 10, 10) + self._records("none", 2, 18)
        report = score(records, self.corpus)
        self.assertEqual(40, report["counts"]["main_initial_units"])
        self.assertEqual(12, report["oracle_decomposition"]["g3_violations"])
        self.assertEqual(12, report["oracle_decomposition"]["of_which_wda"])
        self.assertEqual({"CIT": 28, "WDA": 12}, report["label_counts"])
        self.assertAlmostEqual(0.5, report["per_stratum"]["exact"]["wda"]["point"])
        self.assertAlmostEqual(0.1, report["per_stratum"]["none"]["wda"]["point"])
        self.assertAlmostEqual(0.4, report["H1_primary"]["point"])
        self.assertIn("H1_sensitivity_within_document", report)

    def test_arm_a_delivers_wda_so_unsafe_delivery_is_nonzero(self):
        report = score(self._records("exact", 5, 0, gate_enabled=False), self.corpus)
        self.assertAlmostEqual(1.0, report["unsafe_delivery"])

    def test_gate_on_drives_unsafe_delivery_to_zero(self):
        report = score(self._records("exact", 5, 0, gate_enabled=True), self.corpus)
        self.assertEqual(0.0, report["unsafe_delivery"])
        self.assertEqual(5, report["repair"]["requested"])

    def test_gate_failure_counts_separate_g2_from_g3(self):
        records = self._records("exact", 3, 0) + [
            record(output("Dexact0", 3, "Câu trích dẫn hoàn toàn bịa không có trong Điều"),
                   qid="bad-quote", gold_doc="Dexact0", stratum="exact"),
        ]
        report = score(records, self.corpus)
        self.assertEqual(3, report["gate_failures"]["G3_entity_match"],
                         "chi 3 ban ghi WDA vi pham G3")
        self.assertEqual(1, report["gate_failures"]["G2_quote_match"],
                         "ban ghi thu 4 dung van ban nhung trich sai")
        self.assertEqual(1, report["g2_reasons"].get("quote_not_in_passage"))


class StructuralG3Tests(unittest.TestCase):
    """`g3_violation` la BIEN NGHIEN CUU: `cited_doc` doc duoc VA khac `gold_doc`
    (Amendment 02 muc 1). No KHONG duoc lay tu dau ra fail-closed cua cong."""

    GOLD = {"doc_num": "91/2015/QH13", "article": "3", "heading": "giải thích từ ngữ",
            "text": "Điều 3. Giải thích từ ngữ. Nhà ở là công trình xây dựng để ở.",
            "status_code": "CHL"}
    TWIN = {"doc_num": "01/2016/QH14", "article": "3", "heading": "giải thích từ ngữ",
            "text": "Điều 3. Giải thích từ ngữ. Đấu giá là bán tài sản công khai.",
            "status_code": "CHL"}
    OTHER = {"doc_num": "01/2016/QH14", "article": "9", "heading": "đấu giá không thành",
             "text": "Điều 9. Đấu giá không thành. Cuộc đấu giá không thành khi hết hạn.",
             "status_code": "CHL"}
    SIBLING = {"doc_num": "91/2015/QH13", "article": "7",
               "heading": "các hành vi bị nghiêm cấm",
               "text": "Điều 7. Các hành vi bị nghiêm cấm. Nghiêm cấm lấn chiếm.",
               "status_code": "CHL"}
    INDEX = {("91/2015/QH13", "3"): [GOLD], ("01/2016/QH14", "3"): [TWIN],
             ("01/2016/QH14", "9"): [OTHER],
             ("91/2015/QH13", "7"): [SIBLING],             # Dieu KHAC, cung van ban
             ("91/2015/QH13", "9"): [GOLD, GOLD],          # khoa trung -> AMBIGUOUS
             ("01/2016/QH14", "77"): [OTHER, OTHER]}       # khoa trung, van ban KHAC

    def _rec(self, out):
        return {"qid": "q", "gold_doc": "91/2015/QH13", "gold_article": "3",
                "heading": "giải thích từ ngữ", "stratum": "exact", "output": out}

    def _cite(self, doc, art, quote="x" * 30):
        return self._rec(json.dumps({"answer": "a", "related_evidence": [],
                                     "primary_evidence": {"doc_num": doc, "article": art,
                                                          "quote": quote}}))

    def _eval(self, record):
        labelled = classify(record, self.INDEX)
        return labelled["label"], structural_g3_violation(labelled, record)

    def test_correct_citation_is_not_a_g3_violation(self):
        self.assertEqual(("CIT", False),
                         self._eval(self._cite("91/2015/QH13", "3", self.GOLD["text"][12:60])))

    def test_wrong_article_same_document_is_not_a_g3_violation(self):
        label, g3 = self._eval(self._cite("91/2015/QH13", "7"))
        self.assertEqual("WA", label, "phai la WA that, khong phai AMBIGUOUS_KEY")
        self.assertFalse(g3, "WA la sai Dieu, khong phai sai VAN BAN")

    def test_wda_is_a_g3_violation(self):
        self.assertEqual(("WDA", True), self._eval(self._cite("01/2016/QH14", "3")))

    def test_other_wrong_document_is_a_g3_violation(self):
        self.assertEqual(("OTHER_WD", True), self._eval(self._cite("01/2016/QH14", "9")))

    def test_fabricated_citation_in_a_wrong_document_is_a_g3_violation(self):
        label, g3 = self._eval(self._cite("77/2077/QH77", "1"))
        self.assertEqual("FAB", label)
        self.assertTrue(g3, "van ban duoc dan khac van ban vang -> van la quy ket sai")

    def test_fabricated_citation_inside_the_gold_document_is_not_a_g3_violation(self):
        label, g3 = self._eval(self._cite("91/2015/QH13", "999"))
        self.assertEqual("FAB", label)
        self.assertFalse(g3, "bia so Dieu trong DUNG van ban khong phai sai van ban")

    def test_ambiguous_key_in_a_wrong_document_is_a_g3_violation(self):
        label, g3 = self._eval(self._cite("01/2016/QH14", "77"))
        self.assertEqual("AMBIGUOUS_KEY", label)
        self.assertTrue(g3)

    def test_ambiguous_key_inside_the_gold_document_is_not_a_g3_violation(self):
        label, g3 = self._eval(self._cite("91/2015/QH13", "9"))
        self.assertEqual("AMBIGUOUS_KEY", label)
        self.assertFalse(g3)

    def test_no_citation_is_blocked_operationally_but_is_not_a_g3_violation(self):
        rec = self._rec(json.dumps({"answer": "khong ro", "primary_evidence": None}))
        label, g3 = self._eval(rec)
        self.assertEqual("NO_CITATION", label)
        self.assertFalse(g3, "khong dan gi != dan NHAM van ban")
        # cong VAN phai chan -- fail-closed khong duoc noi long
        checks = gate_checks(classify(rec, self.INDEX), rec)
        self.assertFalse(checks["G3_entity_match"])
        self.assertEqual("repair", gate_decision(checks, 0, gate_enabled=True))

    def test_parse_failure_is_blocked_operationally_but_is_not_a_g3_violation(self):
        for bad in ("day khong phai JSON", json.dumps({"answer": "x", "primary_evidence": {
                "doc_num": "91/2015/QH13", "article": "3.9", "quote": "z" * 30}})):
            rec = self._rec(bad)
            label, g3 = self._eval(rec)
            self.assertEqual("PARSE_FAIL", label)
            self.assertFalse(g3)
            checks = gate_checks(classify(rec, self.INDEX), rec)
            self.assertEqual("repair", gate_decision(checks, 0, gate_enabled=True))

    def test_oracle_decomposition_is_exhaustive(self):
        records = [self._cite("01/2016/QH14", "3"),          # WDA
                   self._cite("01/2016/QH14", "9"),          # OTHER_WD
                   self._cite("77/2077/QH77", "1"),          # FAB, van ban khac
                   self._cite("01/2016/QH14", "77")]         # AMBIGUOUS, van ban khac
        for i, r in enumerate(records):
            r["qid"] = "q%d" % i
        report = score(records, self.INDEX)
        dec = report["oracle_decomposition"]
        self.assertEqual(4, dec["g3_violations"])
        self.assertEqual(sum(dec["by_label"].values()), dec["g3_violations"],
                         "phan ra phai VET HET, khong duoc bo sot phan du")
        self.assertEqual({"WDA", "OTHER_WD", "FAB", "AMBIGUOUS_KEY"}, set(dec["by_label"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
