# -*- coding: utf-8 -*-
"""Fixture cho judge.py - ham thuan, KHONG goi API, $0.

Chay:  python -m unittest test_judge -q
"""
from __future__ import annotations

import unittest

from judge import (
    BUILD_INPUT,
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
