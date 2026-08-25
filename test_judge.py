# -*- coding: utf-8 -*-
"""Fixture cho judge.py - ham thuan, KHONG goi API, $0.

Chay:  python -m unittest test_judge -q
"""
from __future__ import annotations

import unittest
from pathlib import Path

from judge import (
    BUILD_INPUT,
    completed_judgements,
    judge_unit_key,
    C1_PROMPT,
    C2_PROMPT,
    JUDGE_SCHEMA,
    JUDGE_TYPES,
    PROMPTS,
    c1_input,
    c2_input,
)

RECORD = {
    "qid": "pilot-exact-21_2023_QH15-29",
    "question": 'Trong Luật Dân số (số 21/2023/QH15), quy định về "X" nằm ở Điều nào?',
    "output": '{"answer": "...", "primary_evidence": {"doc_num": "99/9999/QH99",'
              ' "article": "7", "quote": "abc"}}',
}
CONTEXT = "[1] Luật Dân số (số 21/2023/QH15) — Điều 29. ...\n\n[2] ..."


class ContractTests(unittest.TestCase):
    def test_both_registered_judges_exist(self):
        self.assertEqual(("c1_generic", "c2_targeted"), JUDGE_TYPES)
        self.assertEqual(set(JUDGE_TYPES), set(PROMPTS))
        self.assertEqual(set(JUDGE_TYPES), set(BUILD_INPUT))

    def test_verdict_is_a_closed_enum(self):
        self.assertEqual(["PASS", "FAIL"], JUDGE_SCHEMA["properties"]["verdict"]["enum"],
                         "verdict tu do -> scorer phai doan y")
        self.assertEqual(["verdict", "reason"], JUDGE_SCHEMA["required"])


class C1IsGenericTests(unittest.TestCase):
    """C1 la DUONG CO SO CHUNG. Nhac no ve quy ket van ban la dan dung phep so
    theo huong co loi cho cong tat dinh - Amendment 01 muc C4."""

    def test_c1_never_mentions_document_attribution(self):
        low = C1_PROMPT.lower()
        for leak in ("số hiệu", "đúng văn bản", "người hỏi nêu"):
            self.assertNotIn(leak, low, "C1 bi ro ri muc tieu cua G3: %r" % leak)

    def test_c1_asks_about_faithfulness(self):
        self.assertIn("faithfulness", C1_PROMPT.lower())

    def test_c2_does_ask_about_document_attribution(self):
        self.assertIn("số hiệu", C2_PROMPT.lower())
        self.assertIn("văn bản", C2_PROMPT.lower())


class InputShapeTests(unittest.TestCase):
    def test_c1_sees_the_full_context(self):
        out = c1_input(RECORD, CONTEXT)
        self.assertIn(CONTEXT, out, "RAGAS-style faithfulness phai thay ngu canh")
        self.assertIn(RECORD["question"], out)
        self.assertIn(RECORD["output"], out)

    def test_c2_is_cheaper_because_it_skips_the_context(self):
        out = c2_input(RECORD, CONTEXT)
        self.assertNotIn(CONTEXT, out, "C2 chi hoi quy ket van ban, khong can ngu canh")
        self.assertIn(RECORD["question"], out)
        self.assertIn(RECORD["output"], out)
        self.assertLess(len(out), len(c1_input(RECORD, CONTEXT)),
                        "bang ngan sach Amendment 03 cho C2 re hon C1 moi luot")


class TemperatureTests(unittest.TestCase):
    def test_judge_is_not_pinned_to_zero_temperature(self):
        """PROTOCOL muc H4 do CHINH do lech giua cac luot judge. Ep temperature=0
        la tu tay xoa con so can do."""
        import inspect

        import judge
        src = inspect.getsource(judge.judge_one)
        self.assertIn("temperature=1.0", src)
        self.assertNotIn("temperature=0.0", src)


class JudgeResumeTests(unittest.TestCase):
    """3.291 lan cham khong duoc phu thuoc vao mot tien trinh hoan hao: sau khi mot
    phan quyet DA TRA TIEN nam tren dia, crash khong duoc bat mua lai no."""

    def _row(self, qid, gen_run=1, jtype="c1_generic", jrun=1):
        return {"qid": qid, "generation_run_id": gen_run, "judge_type": jtype,
                "judge_run_id": jrun, "judge_verdict": "PASS"}

    def test_identity_separates_generation_run_judge_type_and_judge_run(self):
        keys = {judge_unit_key(self._row("q1")),
                judge_unit_key(self._row("q1", gen_run=2)),
                judge_unit_key(self._row("q1", jtype="c2_targeted")),
                judge_unit_key(self._row("q1", jrun=3))}
        self.assertEqual(4, len(keys), "bon truong deu phai tham gia dinh danh")

    def test_completed_judgements_reads_back_what_was_written(self):
        import json as _json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "judge_records.jsonl"
            rows = [self._row("q1"), self._row("q1", jrun=2), self._row("q2")]
            f.write_text("".join(_json.dumps(r) + chr(10) for r in rows), encoding="utf-8")
            self.assertEqual({judge_unit_key(r) for r in rows}, completed_judgements(f))

    def test_a_torn_line_is_skipped_so_that_judgement_is_remade(self):
        import json as _json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "judge_records.jsonl"
            f.write_text(_json.dumps(self._row("q1")) + chr(10), encoding="utf-8")
            with open(f, "a", encoding="utf-8") as h:
                h.write('{"qid": "q2", "generation_ru')
            done = completed_judgements(f)
            self.assertEqual({("q1", 1, "c1_generic", 1)}, done)
            self.assertNotIn(("q2", 1, "c1_generic", 1), done)

    def test_missing_file_means_nothing_judged(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(set(), completed_judgements(Path(d) / "nope.jsonl"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
