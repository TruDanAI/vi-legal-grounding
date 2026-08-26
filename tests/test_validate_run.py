# -*- coding: utf-8 -*-
"""Fixture cho validate_run.py - hien vat tong hop, KHONG goi API.

`validate_run.py` la CONG chan giua buoc 4 va buoc 5 cua lo chinh. Cong hong thi
hoac chan oan mot hien vat tot, hoac cho qua mot hien vat THIEU -- ca hai deu te
hon la khong co cong. Nen chinh cong phai co phep kiem.

Chay:  python -m unittest test_validate_run -q
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from validate_run import validate_arm_a, validate_arm_b

DATA = Path(__file__).resolve().parents[1] / "data"
SUBSET = json.loads((DATA / "repeat_subset.json").read_text(encoding="utf-8"))["qids"]
MAIN_QIDS = [json.loads(l)["qid"]
             for l in (DATA / "questions.jsonl").read_text(encoding="utf-8").splitlines() if l]


def rec(qid, run, role, attempt=0, decision="deliver"):
    return {"qid": qid, "generation_run_id": run, "generation_role": role,
            "repair_attempt": attempt, "error": None, "decision": decision,
            "stratum": "exact", "gold_doc": "d"}


def full_arm_a():
    rows = [rec(q, 1, "main") for q in MAIN_QIDS]
    for run in (2, 3):
        rows += [rec(q, run, "reproducibility") for q in SUBSET]
    return rows


class ArmAGateTests(unittest.TestCase):
    def test_a_correct_artifact_passes(self):
        self.assertTrue(validate_arm_a(full_arm_a()))

    def test_a_missing_record_is_caught(self):
        self.assertFalse(validate_arm_a(full_arm_a()[:-1]))

    def test_a_duplicated_composite_key_is_caught(self):
        rows = full_arm_a()
        rows.append(dict(rows[0]))
        self.assertFalse(validate_arm_a(rows))

    def test_a_repeat_run_mislabelled_as_main_is_caught(self):
        """Day chinh la loi se lam 99 qid bi dem ba lan trong uoc luong chinh."""
        rows = full_arm_a()
        rows[-1]["generation_role"] = "main"
        self.assertFalse(validate_arm_a(rows))

    def test_a_repeat_run_on_the_wrong_qids_is_caught(self):
        rows = full_arm_a()
        for r in rows:
            if r["generation_run_id"] == 2:
                r["qid"] = MAIN_QIDS[0]        # khong con dung subset da dong bang
                break
        self.assertFalse(validate_arm_a(rows))

    def test_a_stray_repair_record_in_arm_a_is_caught(self):
        rows = full_arm_a()
        rows.append(rec(MAIN_QIDS[0], 1, "main", attempt=1))
        self.assertFalse(validate_arm_a(rows), "Arm A chi duoc chua ban ghi ban dau")


class ArmBGateTests(unittest.TestCase):
    BASE = [rec("q1", 1, "main"), rec("q2", 1, "main")]

    def test_clean_trajectories_pass(self):
        rows = [rec("q1", 1, "main", 0, "deliver"),
                rec("q2", 1, "main", 0, "repair"), rec("q2", 1, "main", 1, "block")]
        self.assertTrue(validate_arm_b(rows, self.BASE))

    def test_a_repair_trajectory_missing_attempt1_is_caught(self):
        rows = [rec("q1", 1, "main", 0, "deliver"), rec("q2", 1, "main", 0, "repair")]
        self.assertFalse(validate_arm_b(rows, self.BASE), "thieu attempt1 -> hien vat thieu")

    def test_an_orphan_attempt1_is_caught(self):
        rows = [rec("q1", 1, "main", 0, "deliver"), rec("q1", 1, "main", 1, "block"),
                rec("q2", 1, "main", 0, "deliver")]
        self.assertFalse(validate_arm_b(rows, self.BASE),
                         "attempt1 ma attempt0 khong doi sua")

    def test_a_second_repair_is_caught(self):
        rows = [rec("q1", 1, "main", 0, "deliver"),
                rec("q2", 1, "main", 0, "repair"), rec("q2", 1, "main", 1, "block"),
                rec("q2", 1, "main", 2, "block")]
        self.assertFalse(validate_arm_b(rows, self.BASE), "PROTOCOL cho dung MOT luot sua")


if __name__ == "__main__":
    unittest.main(verbosity=2)
