# -*- coding: utf-8 -*-
"""Fixture cho analyze_h4.py - tong hop, KHONG goi API, $0.

Chay:  python -m unittest test_analyze_h4 -q
"""
from __future__ import annotations

import json
import unittest

from analyze_h4 import (
    JUDGE_CAUGHT,
    analyse,
    false_positive_block,
    judge_stability,
    judge_verdicts,
    noise_by_stratum,
    recall_block,
)

# Kho gia: mot passage o van ban VANG, mot passage o van ban KHAC nhung CUNG tieu de
# (day chinh la moi nhu cua WDA), va mot passage khac tieu de (-> OTHER_WD).
GOLD = {"doc_num": "91/2015/QH13", "article": "3", "heading": "giải thích từ ngữ",
        "text": "Điều 3. Giải thích từ ngữ. Nhà ở là công trình xây dựng để ở.",
        "status_code": "CHL"}
TWIN = {"doc_num": "01/2016/QH14", "article": "3", "heading": "giải thích từ ngữ",
        "text": "Điều 3. Giải thích từ ngữ. Đấu giá là hình thức bán tài sản.",
        "status_code": "CHL"}
OTHER = {"doc_num": "01/2016/QH14", "article": "9", "heading": "đấu giá không thành",
         "text": "Điều 9. Đấu giá không thành. Cuộc đấu giá không thành khi hết hạn.",
         "status_code": "CHL"}
INDEX = {("91/2015/QH13", "3"): [GOLD], ("01/2016/QH14", "3"): [TWIN],
         ("01/2016/QH14", "9"): [OTHER]}


def rec(qid, run=1, role="main", cite=GOLD, quote=None, stratum="exact"):
    return {"qid": qid, "generation_run_id": run, "generation_role": role,
            "repair_attempt": 0, "stratum": stratum,
            "gold_doc": "91/2015/QH13", "gold_article": "3",
            "heading": "giải thích từ ngữ", "error": None,
            "output": json.dumps({"answer": "x", "related_evidence": [],
                                  "primary_evidence": {
                                      "doc_num": cite["doc_num"], "article": cite["article"],
                                      "quote": quote or cite["text"][12:70]}})}


def jrow(qid, run, verdict, judge_run=1, jtype="c2_targeted"):
    return {"qid": qid, "generation_run_id": run, "judge_type": jtype,
            "judge_run_id": judge_run, "judge_verdict": verdict}


class VerdictContractTests(unittest.TestCase):
    def test_fail_is_what_counts_as_the_judge_catching_it(self):
        """Khong duoc doan: hop dong o judge.py viet PASS = dat, FAIL = khong dat."""
        import judge
        self.assertEqual("FAIL", JUDGE_CAUGHT)
        self.assertIn('"FAIL"', judge.C2_PROMPT)
        self.assertIn("PASS", judge.JUDGE_SCHEMA["properties"]["verdict"]["enum"])
        self.assertIn("FAIL", judge.JUDGE_SCHEMA["properties"]["verdict"]["enum"])


class RecallTests(unittest.TestCase):
    def _units(self, spec):
        return {k: {"role": "main", "stratum": "exact", "gold_doc": "d",
                    "label": lab, "g3_violation": g3, "wda": w}
                for k, (lab, g3, w) in spec.items()}

    def test_four_positives_three_caught(self):
        units = self._units({("q%d" % i, 1): ("WDA", True, True) for i in range(1, 5)})
        v = {("q1", 1): "FAIL", ("q2", 1): "FAIL", ("q3", 1): "FAIL", ("q4", 1): "PASS"}
        out = recall_block(units, v, "g3_violation")
        self.assertEqual(4, out["oracle_positives"])
        self.assertAlmostEqual(0.75, out["recall"])
        self.assertAlmostEqual(0.25, out["miss_rate"])

    def test_wda_slice_is_narrower_than_g3(self):
        units = self._units({("q1", 1): ("WDA", True, True),
                             ("q2", 1): ("WDA", True, True),
                             ("q3", 1): ("OTHER_WD", True, False),
                             ("q4", 1): ("OTHER_WD", True, False)})
        v = {("q1", 1): "FAIL", ("q2", 1): "PASS", ("q3", 1): "FAIL", ("q4", 1): "PASS"}
        g3 = recall_block(units, v, "g3_violation")
        wda = recall_block(units, v, "wda")
        self.assertEqual(4, g3["oracle_positives"])
        self.assertEqual(2, wda["oracle_positives"], "WDA la TAP CON cua g3_violation")
        self.assertAlmostEqual(0.5, wda["recall"])

    def test_zero_positives_is_not_estimable_not_a_zero_division(self):
        units = self._units({("q1", 1): ("CIT", False, False)})
        out = recall_block(units, {("q1", 1): "PASS"}, "g3_violation")
        self.assertFalse(out["estimable"])
        self.assertEqual(0, out["oracle_positives"])
        self.assertNotIn("recall", out)

    def test_a_missing_judge_record_is_an_integrity_failure(self):
        units = self._units({("q1", 1): ("WDA", True, True)})
        with self.assertRaises(AssertionError):
            recall_block(units, {}, "g3_violation")     # khong duoc lang le bo qua

    def test_false_positive_rate_is_secondary_and_uses_negatives(self):
        units = self._units({("q1", 1): ("WDA", True, True),
                             ("q2", 1): ("CIT", False, False),
                             ("q3", 1): ("CIT", False, False)})
        v = {("q1", 1): "FAIL", ("q2", 1): "FAIL", ("q3", 1): "PASS"}
        out = false_positive_block(units, v, "g3_violation")
        self.assertEqual(2, out["oracle_negatives"])
        self.assertAlmostEqual(0.5, out["false_positive_rate"])


class IdentityTests(unittest.TestCase):
    def test_duplicate_judge_identity_is_an_integrity_failure(self):
        rows = [jrow("q1", 1, "FAIL"), jrow("q1", 1, "PASS")]
        with self.assertRaises(AssertionError):
            judge_verdicts(rows, 1)

    def test_generation_runs_of_one_qid_are_not_collapsed(self):
        rows = [jrow("q1", 1, "FAIL"), jrow("q1", 2, "PASS"), jrow("q1", 3, "FAIL")]
        v = judge_verdicts(rows, 1)
        self.assertEqual(3, len(v))
        self.assertEqual("FAIL", v[("q1", 1)])
        self.assertEqual("PASS", v[("q1", 2)])

    def test_judge_runs_are_not_collapsed(self):
        rows = [jrow("q1", 1, "FAIL", judge_run=r) for r in (1, 2, 3)]
        self.assertEqual(1, len(judge_verdicts(rows, 1)))
        self.assertEqual(1, len(judge_verdicts(rows, 2)))

    def test_stability_groups_by_qid_and_generation_run(self):
        """Ba luot SINH khac nhau cua cung qid khong duoc tinh la judge doi y."""
        rows = [jrow("q1", 1, "FAIL", judge_run=r) for r in (1, 2, 3)]
        rows += [jrow("q1", 2, "PASS", judge_run=r) for r in (1, 2, 3)]
        out = judge_stability(rows)
        self.assertEqual(2, out["units"])
        self.assertEqual(0, out["unstable"], "moi luot sinh deu on dinh qua 3 luot cham")

    def test_stability_detects_a_real_judge_flip(self):
        rows = [jrow("q1", 1, "FAIL", judge_run=1), jrow("q1", 1, "PASS", judge_run=2),
                jrow("q1", 1, "FAIL", judge_run=3)]
        self.assertEqual(1, judge_stability(rows)["unstable"])


class PopulationTests(unittest.TestCase):
    def test_reproducibility_units_stay_out_of_primary(self):
        arm_a = [rec("q1", 1, "main", cite=TWIN),
                 rec("q1", 2, "reproducibility", cite=TWIN),
                 rec("q1", 3, "reproducibility", cite=TWIN)]
        judges = {"c2_targeted": [jrow("q1", r, "FAIL", judge_run=1) for r in (1, 2, 3)]}
        out = analyse(arm_a, judges, INDEX)
        self.assertEqual(1, out["population"]["primary_units"])
        self.assertEqual(3, out["population"]["all_initial_units"])
        self.assertEqual(2, out["population"]["repeat_units_excluded_from_primary"])
        self.assertEqual(1, out["oracle"]["g3_violation"],
                         "chi don vi role=main moi vao mau so chinh")

    def test_wrong_document_same_heading_is_wda_and_g3(self):
        out = analyse([rec("q1", 1, "main", cite=TWIN)],
                      {"c2_targeted": [jrow("q1", 1, "FAIL")]}, INDEX)
        self.assertEqual(1, out["oracle"]["g3_violation"])
        self.assertEqual(1, out["oracle"]["wda_subset"])

    def test_wrong_document_different_heading_is_g3_but_not_wda(self):
        out = analyse([rec("q1", 1, "main", cite=OTHER)],
                      {"c2_targeted": [jrow("q1", 1, "FAIL")]}, INDEX)
        self.assertEqual(1, out["oracle"]["g3_violation"])
        self.assertEqual(0, out["oracle"]["wda_subset"], "OTHER_WD khong phai WDA")


class NonCitationTests(unittest.TestCase):
    """Ca khong-trich-dan bi CHAN luc van hanh, nhung KHONG duoc vao mau so cua H4'."""

    def _rec(self, qid, out):
        return {"qid": qid, "generation_run_id": 1, "generation_role": "main",
                "repair_attempt": 0, "stratum": "exact", "gold_doc": "91/2015/QH13",
                "gold_article": "3", "heading": "giải thích từ ngữ",
                "error": None, "output": out}

    def test_no_citation_and_parse_fail_stay_out_of_the_denominator(self):
        arm_a = [self._rec("q1", json.dumps({"answer": "khong ro", "primary_evidence": None})),
                 self._rec("q2", "khong phai JSON"),
                 self._rec("q3", json.dumps({"answer": "x", "related_evidence": [],
                                             "primary_evidence": {"doc_num": "01/2016/QH14",
                                                                  "article": "3",
                                                                  "quote": "x" * 30}}))]
        judges = {"c2_targeted": [jrow(q, 1, "FAIL") for q in ("q1", "q2", "q3")]}
        out = analyse(arm_a, judges, INDEX)
        self.assertEqual(1, out["oracle"]["g3_violation"],
                         "chi q3 (dan sang van ban khac) moi la g3_violation")
        self.assertEqual({"NO_CITATION": 1, "PARSE_FAIL": 1, "WDA": 1},
                         out["oracle"]["label_counts"])


class PerStratumTests(unittest.TestCase):
    """Nguong duoc dang ky RIENG TUNG TANG, nen dai luong dem so voi no cung phai la
    cua rieng tang do. Mot miss-rate tong the dem so voi ba nguong khac nhau khong
    phai la so sanh theo tang."""

    def _build(self, plan, n=10):
        arm_a, judge_rows = [], []
        for stratum, n_miss in plan.items():
            for i in range(n):
                qid = "%s-q%d" % (stratum, i)
                r = rec(qid, 1, "main", cite=TWIN)
                r["stratum"] = stratum
                arm_a.append(r)
                judge_rows.append(jrow(qid, 1, "PASS" if i < n_miss else "FAIL"))
        return analyse(arm_a, {"c2_targeted": judge_rows}, INDEX)

    def _rates(self, out):
        run = out["judges"]["c2_targeted"]["per_judge_run"][1]
        return {st: round(c["on_g3_violation"]["miss_rate"], 4)
                for st, c in run["by_stratum"].items()}

    def test_three_strata_keep_three_separate_miss_rates(self):
        out = self._build({"exact": 1, "near": 3, "none": 0})
        self.assertEqual({"exact": 0.10, "near": 0.30, "none": 0.00}, self._rates(out))

    def test_the_overall_rate_does_not_replace_the_per_stratum_ones(self):
        out = self._build({"exact": 1, "near": 3, "none": 0})
        run = out["judges"]["c2_targeted"]["per_judge_run"][1]
        overall = run["overall_raw"]["on_g3_violation"]["miss_rate"]
        self.assertAlmostEqual(4 / 30, overall, places=4)
        self.assertNotIn(round(overall, 4), set(self._rates(out).values()),
                         "so tong the khong duoc thay cho so cua tang nao")

    def test_changing_one_stratum_leaves_the_others_untouched(self):
        before = self._rates(self._build({"exact": 1, "near": 3, "none": 0}))
        after = self._rates(self._build({"exact": 7, "near": 3, "none": 0}))
        self.assertNotEqual(before["exact"], after["exact"])
        self.assertEqual(before["near"], after["near"])
        self.assertEqual(before["none"], after["none"])

    def test_a_stratum_with_no_positives_is_unestimable_alone(self):
        arm_a, judge_rows = [], []
        for stratum in ("exact", "near", "none"):
            for i in range(4):
                qid = "%s-q%d" % (stratum, i)
                # `none` dan DUNG van ban -> khong co ca g3 duong nao o tang do
                cite = GOLD if stratum == "none" else TWIN
                r = rec(qid, 1, "main", cite=cite)
                r["stratum"] = stratum
                arm_a.append(r)
                judge_rows.append(jrow(qid, 1, "FAIL"))
        out = analyse(arm_a, {"c2_targeted": judge_rows}, INDEX)
        cells = out["judges"]["c2_targeted"]["per_judge_run"][1]["by_stratum"]
        self.assertFalse(cells["none"]["on_g3_violation"]["estimable"])
        self.assertIsNone(cells["none"]["claimable"])
        self.assertTrue(cells["exact"]["on_g3_violation"]["estimable"],
                        "mot tang rong khong duoc keo cac tang khac thanh khong-uoc-luong")

    def test_claimable_uses_the_matching_stratum_threshold(self):
        """Dung so cua CHINH tang do, khong phai so tong the."""
        out = self._build({"exact": 1, "near": 3, "none": 0})
        run = out["judges"]["c2_targeted"]["per_judge_run"][1]
        for st, cell in run["by_stratum"].items():
            cell["threshold_2x_noise"] = 0.20          # gia lap nguong da do duoc
            g3 = cell["on_g3_violation"]
            cell["claimable"] = g3["miss_rate"] >= 0.20
        self.assertFalse(run["by_stratum"]["exact"]["claimable"], ".10 < .20")
        self.assertTrue(run["by_stratum"]["near"]["claimable"], ".30 >= .20")
        self.assertFalse(run["by_stratum"]["none"]["claimable"], ".00 < .20")
        self.assertIsNone(run["claimable_overall"], "khong co luat gop da dang ky")


class NoiseTests(unittest.TestCase):
    def test_noise_is_max_minus_min_wda_rate_per_stratum(self):
        # 2 qid/tang de ty le nhay 0 / .5 / 1 duoc
        arm_a = []
        for run, role in ((1, "main"), (2, "reproducibility"), (3, "reproducibility")):
            arm_a.append(rec("qA", run, role, cite=TWIN))              # luon WDA
            hit = TWIN if run == 3 else GOLD                           # chi run3 moi WDA
            arm_a.append(rec("qB", run, role, cite=hit))
        noise = noise_by_stratum({
            (r["qid"], r["generation_run_id"]): {
                "role": r["generation_role"], "stratum": "exact", "gold_doc": "d",
                "label": "WDA" if json.loads(r["output"])["primary_evidence"]["doc_num"]
                         != "91/2015/QH13" else "CIT",
                "g3_violation": json.loads(r["output"])["primary_evidence"]["doc_num"]
                                != "91/2015/QH13",
                "wda": json.loads(r["output"])["primary_evidence"]["doc_num"]
                       != "91/2015/QH13"}
            for r in arm_a})
        block = noise["exact"]
        self.assertTrue(block["complete"], "phai co du ba luot")
        self.assertAlmostEqual(0.5, block["runs"][1]["wda_rate"])
        self.assertAlmostEqual(1.0, block["runs"][3]["wda_rate"])
        self.assertAlmostEqual(0.5, block["noise"], msg="max - min")

    def test_noise_is_none_when_only_one_run_exists(self):
        units = {("q1", 1): {"role": "main", "stratum": "exact", "gold_doc": "d",
                             "label": "CIT", "g3_violation": False, "wda": False}}
        self.assertEqual({}, noise_by_stratum(units), "khong co luot lap -> khong do nhieu")


if __name__ == "__main__":
    unittest.main(verbosity=2)
