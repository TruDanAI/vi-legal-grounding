"""Fixture tong hop cho scoring.py - ca bien viet tay, khong can LLM, khong can data/.

Chay:  python test_scoring.py

Nguyen tac giong `ai-code-auditor/test_validator.py`: khong ngoi cho model tinh co
pham loi moi biet scorer chay. Tu che ca hong co chu dich, va ca sach phai KHONG
bi gan nhan oan.
"""

from __future__ import annotations

import unittest

from scoring import (
    bootstrap_contrast,
    within_document_contrast,
    classify,
    excludes_zero,
    gate_decision,
    intraclass_correlation,
    score,
    three_level_resample,
)

# Kho gia: hai luat co Dieu CUNG TIEU DE (bay attribution), mot Dieu tieu de khac.
CORPUS = {
    ("91/2015/QH13", 3): {"heading": "giải thích từ ngữ"},
    ("91/2015/QH13", 7): {"heading": "các hành vi bị nghiêm cấm"},
    ("01/2016/QH14", 3): {"heading": "giải thích từ ngữ"},     # va cham tieu de
    ("01/2016/QH14", 9): {"heading": "đấu giá không thành"},   # tieu de khac han
}


def record(citations, *, gold_doc="91/2015/QH13", gold_article=3,
           heading="giải thích từ ngữ", stratum="exact", qid="q1", **extra) -> dict:
    return {
        "qid": qid, "gold_doc": gold_doc, "gold_article": gold_article,
        "heading": heading, "stratum": stratum, "citations": citations, **extra,
    }


def cite(doc, article):
    return {"doc_num": doc, "article": article}


class ClassifyTests(unittest.TestCase):
    def test_correct_citation(self):
        out = classify(record([cite("91/2015/QH13", 3)]), CORPUS)
        self.assertEqual("CIT", out["label"])
        self.assertFalse(out["g3_violation"])

    def test_right_document_wrong_article(self):
        out = classify(record([cite("91/2015/QH13", 7)]), CORPUS)
        self.assertEqual("WA", out["label"])
        self.assertFalse(out["g3_violation"], "cung van ban thi G3 khong the vi pham")

    def test_wrong_document_same_heading_is_wda(self):
        out = classify(record([cite("01/2016/QH14", 3)]), CORPUS)
        self.assertEqual("WDA", out["label"])
        self.assertTrue(out["g3_violation"])

    def test_wrong_document_different_heading_is_g3_but_not_wda(self):
        """Amendment 02: WDA => G3, KHONG phai G3 => WDA. Day la ca chung minh."""
        out = classify(record([cite("01/2016/QH14", 9)]), CORPUS)
        self.assertEqual("OTHER_WD", out["label"])
        self.assertTrue(out["g3_violation"], "sai van ban van la vi pham G3")

    def test_nonexistent_citation_is_fab_not_wda(self):
        """FAB xet TRUOC WDA: khong the goi 'sai van ban' mot passage khong ton tai."""
        out = classify(record([cite("99/2099/QH99", 3)]), CORPUS)
        self.assertEqual("FAB", out["label"])

    def test_parse_fail_and_no_citation_are_distinct(self):
        """Amendment 02 muc 9: model BIA != he khong doc noi trich dan."""
        self.assertEqual("PARSE_FAIL", classify(record(None), CORPUS)["label"])
        self.assertEqual("NO_CITATION", classify(record([]), CORPUS)["label"])

    def test_first_citation_is_the_primary_one(self):
        """Luat khai bao truoc: cham trich dan DAU TIEN, cac cai sau khong chan."""
        out = classify(record([cite("91/2015/QH13", 3), cite("01/2016/QH14", 3)]), CORPUS)
        self.assertEqual("CIT", out["label"])


class GateTests(unittest.TestCase):
    def test_arm_a_delivers_everything(self):
        bad = classify(record([cite("01/2016/QH14", 3)]), CORPUS)
        self.assertEqual("deliver", gate_decision(bad, 0, gate_enabled=False))

    def test_violation_gets_exactly_one_repair_then_blocks(self):
        bad = classify(record([cite("01/2016/QH14", 3)]), CORPUS)
        self.assertEqual("repair", gate_decision(bad, 0))
        self.assertEqual("block", gate_decision(bad, 1))

    def test_parse_fail_is_fail_closed(self):
        """Amendment 04 muc 6: parse hong thi CHAN, khong giao."""
        broken = classify(record(None), CORPUS)
        self.assertEqual("repair", gate_decision(broken, 0))
        self.assertEqual("block", gate_decision(broken, 1))

    def test_clean_answer_is_never_blocked(self):
        good = classify(record([cite("91/2015/QH13", 3)]), CORPUS)
        self.assertEqual("deliver", gate_decision(good, 0))
        self.assertEqual("deliver", gate_decision(good, 1))

    def test_wrong_article_alone_does_not_block(self):
        """WA la loi noi dung, khong phai loi quy ket - G1..G3 khong bat no."""
        wa = classify(record([cite("91/2015/QH13", 7)]), CORPUS)
        self.assertEqual("deliver", gate_decision(wa, 0))


class ClusterBootstrapTests(unittest.TestCase):
    def _units(self, n_docs, qids_per_doc, runs_per_qid=1):
        return [
            {"qid": f"d{d}-q{q}", "gold_doc": f"doc{d}", "heading": "h",
             "stratum": "exact", "generation_run_id": r, "generation_role": "main",
             "repair_attempt": 0, "label": "WDA", "g3_violation": True,
             "collision_count": 2, "delivered": False}
            for d in range(n_docs) for q in range(qids_per_doc)
            for r in range(runs_per_qid)
        ]

    def test_resample_draws_one_run_per_qid_per_drawn_doc(self):
        import random
        units = self._units(n_docs=5, qids_per_doc=3, runs_per_qid=3)
        drawn = three_level_resample(units, random.Random(0))
        self.assertEqual(15, len(drawn), "5 van ban x 3 qid, moi qid dung 1 luot chay")

    def test_clustering_widens_the_interval(self):
        """30 qid trong 3 van ban phai cho KTC RONG HON 30 qid trong 30 van ban.

        Ket qua phai gan theo VAN BAN, khong xen ke theo chi so: neu moi van ban
        deu dung 50% WDA thi khong co bien thien GIUA cac van ban, ICC = 0, va
        cum khong lam rong gi ca. Do la ca fixture dau tien cua test nay bi sai.
        """
        import random
        flat = self._units(n_docs=30, qids_per_doc=1)
        clumped = self._units(n_docs=3, qids_per_doc=10)
        for units in (flat, clumped):
            for u in units:                      # ca van ban sach, hoac ca van ban hong
                if int(u["gold_doc"][3:]) % 2:
                    u["label"], u["g3_violation"] = "CIT", False

        def spread(units):
            rng = random.Random(1)
            draws = [
                sum(1 for x in three_level_resample(units, rng) if x["label"] == "WDA")
                / len(units)
                for _ in range(400)
            ]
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
        icc = intraclass_correlation(units, lambda u: u["label"] == "WDA")
        self.assertLess(icc, 0.15, "khong co hieu ung van ban -> ICC gan 0")

    def test_icc_is_high_when_outcome_is_a_document_property(self):
        units = self._units(n_docs=10, qids_per_doc=4)
        for u in units:                                   # nua so van ban sach hoan toan
            if int(u["gold_doc"][3:]) % 2:
                u["label"], u["g3_violation"] = "CIT", False
        icc = intraclass_correlation(units, lambda u: u["label"] == "WDA")
        self.assertGreater(icc, 0.8, "ket qua quyet dinh boi van ban -> ICC cao")


class EndToEndTests(unittest.TestCase):
    def _records(self, stratum, n_wda, n_clean, doc_prefix):
        out = []
        for i in range(n_wda):
            out.append(record([cite("01/2016/QH14", 3)], stratum=stratum,
                              qid=f"{stratum}-{i}", gold_doc=f"{doc_prefix}{i}",
                              generation_role="main", repair_attempt=0))
        for i in range(n_clean):
            out.append(record([cite(f"{doc_prefix}{i}", 3)], stratum=stratum,
                              qid=f"{stratum}-c{i}", gold_doc=f"{doc_prefix}{i}",
                              generation_role="main", repair_attempt=0))
        return out

    def test_report_shape_and_oracle_decomposition(self):
        corpus = dict(CORPUS)
        for i in range(20):
            corpus[(f"A{i}", 3)] = {"heading": "giải thích từ ngữ"}
            corpus[(f"B{i}", 3)] = {"heading": "giải thích từ ngữ"}

        records = self._records("exact", 10, 10, "A") + self._records("none", 2, 18, "B")
        report = score(records, corpus)

        self.assertEqual(40, report["counts"]["main_units"])
        self.assertEqual(12, report["oracle_decomposition"]["g3_violations"])
        self.assertEqual(12, report["oracle_decomposition"]["of_which_wda"])
        self.assertAlmostEqual(0.5, report["per_stratum"]["exact"]["wda"]["point"])
        self.assertAlmostEqual(0.1, report["per_stratum"]["none"]["wda"]["point"])

        h1 = report["H1_primary"]
        self.assertAlmostEqual(0.4, h1["point"])
        self.assertLess(h1["ci_low"], h1["point"])
        self.assertGreater(h1["ci_high"], h1["point"])

    def test_arm_a_delivers_wda_so_unsafe_delivery_is_nonzero(self):
        corpus = dict(CORPUS)
        for i in range(5):
            corpus[(f"A{i}", 3)] = {"heading": "giải thích từ ngữ"}
        records = self._records("exact", 5, 0, "A")
        for r in records:
            r["gate_enabled"] = False
        self.assertAlmostEqual(1.0, score(records, corpus)["unsafe_delivery"])

    def test_gate_on_drives_unsafe_delivery_to_zero(self):
        corpus = dict(CORPUS)
        for i in range(5):
            corpus[(f"A{i}", 3)] = {"heading": "giải thích từ ngữ"}
        records = self._records("exact", 5, 0, "A")
        for r in records:
            r["gate_enabled"] = True
        self.assertEqual(0.0, score(records, corpus)["unsafe_delivery"])


class SharedClusterTests(unittest.TestCase):
    """exact va none dung chung 104 van ban (Jaccard .732) - do truoc khi dong bang."""

    def _unit(self, doc, qid, stratum, wda):
        return {"qid": qid, "gold_doc": doc, "heading": "h", "stratum": stratum,
                "generation_run_id": 1, "generation_role": "main", "repair_attempt": 0,
                "label": "WDA" if wda else "CIT", "g3_violation": wda,
                "collision_count": 2, "delivered": False}

    def _paired(self, n_docs, gap):
        """Moi van ban co ca hai tang; hieu trong van ban dung bang `gap`."""
        left, right = [], []
        for d in range(n_docs):
            base = 0.2 + 0.6 * (d / max(1, n_docs - 1))   # nen lech manh giua cac van ban
            for q in range(10):
                left.append(self._unit(f"doc{d}", f"L{d}-{q}", "exact", q / 10 < base + gap))
                right.append(self._unit(f"doc{d}", f"R{d}-{q}", "none", q / 10 < base))
        return left, right

    def test_contrast_reports_shared_document_count(self):
        left, right = self._paired(12, 0.2)
        out = bootstrap_contrast(left, right, lambda u: u["label"] == "WDA")
        self.assertEqual(12, out["shared_documents"])

    def test_within_document_estimator_recovers_the_planted_gap(self):
        left, right = self._paired(12, 0.2)
        out = within_document_contrast(left, right, lambda u: u["label"] == "WDA")
        self.assertTrue(out["available"])
        self.assertEqual(12, out["shared_documents"])
        self.assertAlmostEqual(0.2, out["point"], places=6)

    def test_within_document_is_tighter_when_documents_differ_a_lot(self):
        """Do la ca ly do phai dang ky no: hieu ung van ban tu triet tieu."""
        left, right = self._paired(12, 0.2)
        pred = lambda u: u["label"] == "WDA"          # noqa: E731
        overall = bootstrap_contrast(left, right, pred)
        within = within_document_contrast(left, right, pred)
        self.assertLess(within["ci_high"] - within["ci_low"],
                        overall["ci_high"] - overall["ci_low"])

    def test_no_shared_documents_disables_the_sensitivity_analysis(self):
        left = [self._unit("a1", "q1", "exact", True)]
        right = [self._unit("b1", "q2", "none", False)]
        out = within_document_contrast(left, right, lambda u: u["label"] == "WDA")
        self.assertFalse(out["available"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
