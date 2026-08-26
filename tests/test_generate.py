# -*- coding: utf-8 -*-
"""Fixture cho generate.py - ham thuan, KHONG goi API, $0.

Chay:  python -m unittest test_generate -q
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from generate import (
    GATE_REASON,
    completed_units,
    heal_jsonl,
    trajectory_complete,
    unit_key,
    MAX_REPAIR,
    PRICING,
    RESPONSE_SCHEMA,
    SYSTEM_PROMPT,
    build_context,
    build_prompt,
    summarise,
    usage_of,
)
from scoring import GATES, parse_output

PASSAGES = [
    {"doc_num": "91/2015/QH13", "doc_title": "Luật Nhà ở", "article": "3",
     "heading": "giải thích từ ngữ", "heading_raw": "Giải thích từ ngữ",
     "text": "Điều 3. Giải thích từ ngữ\n\nNhà ở là công trình xây dựng để ở."},
    {"doc_num": "131/2025/QH15", "doc_title": "Luật SHTT", "article": "11b",
     "heading": "chuyển đổi số", "heading_raw": "Chuyển đổi số",
     "text": "Điều 11b. Chuyển đổi số\n\nNội dung chuyển đổi số về sở hữu trí tuệ."},
]


class ContextTests(unittest.TestCase):
    def test_context_keeps_retrieval_rank_order(self):
        out = build_context(PASSAGES, [1, 0])
        self.assertLess(out.index("[1]"), out.index("[2]"))
        self.assertLess(out.index("11b"), out.index("Điều 3"),
                        "passage hang 1 phai dung truoc hang 2")

    def test_context_shows_suffixed_article_verbatim(self):
        self.assertIn("Điều 11b.", build_context(PASSAGES, [1]))

    def test_prompt_carries_question_and_context(self):
        p = build_prompt("Nhà ở là gì?", build_context(PASSAGES, [0]))
        self.assertIn("Nhà ở là gì?", p)
        self.assertIn("91/2015/QH13", p)


class ContractTests(unittest.TestCase):
    """Schema phai khop dung cai `scoring.parse_output` doc duoc."""

    def test_article_is_declared_string_not_number(self):
        art = RESPONSE_SCHEMA["properties"]["primary_evidence"]["properties"]["article"]
        self.assertEqual("STRING", art["type"],
                         "so hoa `article` la mat hau to 11b ngay tang JSON")

    def test_required_fields_match_the_scorer_contract(self):
        req = RESPONSE_SCHEMA["properties"]["primary_evidence"]["required"]
        self.assertEqual(["doc_num", "article", "quote"], req)

    def test_a_schema_shaped_answer_parses_cleanly(self):
        raw = json.dumps({"answer": "...", "related_evidence": [],
                          "primary_evidence": {"doc_num": "131/2025/QH15",
                                               "article": "11b", "quote": "x" * 25}})
        evidence, failure = parse_output(raw)
        self.assertIsNone(failure)
        self.assertEqual("11b", evidence["article"], "hau to phai song sot")

    def test_every_gate_has_a_repair_reason(self):
        self.assertEqual(set(GATES), set(GATE_REASON),
                         "cong nao chan duoc thi phai noi duoc ly do cho model")

    def test_repair_budget_is_one(self):
        self.assertEqual(1, MAX_REPAIR, "PROTOCOL cho dung MOT luot sua")

    def test_system_prompt_states_the_string_article_rule(self):
        self.assertIn("11b", SYSTEM_PROMPT)
        self.assertIn("20", SYSTEM_PROMPT, "phai neu nguong 20 ky tu cua G2")


class _Usage:
    prompt_token_count = 3153
    candidates_token_count = 210
    total_token_count = 3363
    thoughts_token_count = None      # provider co the bo trong


class UsageTests(unittest.TestCase):
    def test_usage_reads_gemini_fields_and_tolerates_missing(self):
        class R:
            usage_metadata = _Usage()
        u = usage_of(R())
        self.assertEqual(3153, u["prompt_tokens"])
        self.assertEqual(210, u["output_tokens"])
        self.assertEqual(0, u["thoughts_tokens"], "thieu truong -> 0, khong duoc vo")

    def test_usage_of_response_without_metadata_is_all_zero(self):
        class R:
            usage_metadata = None
        self.assertEqual(0, usage_of(R())["total_tokens"])


class SummaryTests(unittest.TestCase):
    def _rec(self, qid, tin, tout, lat, error=None, attempt=0, label="CIT"):
        return {"qid": qid, "repair_attempt": attempt, "label": label,
                "latency_ms": lat, "transport_retries": 0, "error": error,
                "usage": {"prompt_tokens": tin, "output_tokens": tout,
                          "thoughts_tokens": 0, "cached_tokens": 0,
                          "total_tokens": tin + tout}}

    def test_cost_uses_separate_input_and_output_prices(self):
        s = summarise([self._rec("q1", 1_000_000, 1_000_000, 100)], "gemini-2.5-flash-lite")
        self.assertAlmostEqual(0.10 + 0.40, s["cost_usd"]["observed_pilot"], places=6)

    def test_failed_calls_are_counted_but_excluded_from_token_stats(self):
        s = summarise([self._rec("q1", 100, 10, 50),
                       self._rec("q2", 0, 0, 0, error="ServerError: 503")],
                      "gemini-2.5-flash-lite")
        self.assertEqual(1, s["calls"]["api_failures"])
        self.assertEqual(1, s["calls"]["successful"])
        self.assertEqual(100, s["tokens"]["input_median"], "loi API khong duoc keo median ve 0")

    def test_repair_attempts_and_question_count_are_distinct(self):
        s = summarise([self._rec("q1", 10, 1, 5), self._rec("q1", 12, 1, 5, attempt=1)],
                      "gemini-2.5-flash-lite")
        self.assertEqual(1, s["calls"]["questions"])
        self.assertEqual(2, s["calls"]["total"])
        self.assertEqual(1, s["calls"]["repair_attempts"])

    def test_parse_failures_are_surfaced(self):
        s = summarise([self._rec("q1", 10, 1, 5, label="PARSE_FAIL"),
                       self._rec("q2", 10, 1, 5, label="NO_CITATION"),
                       self._rec("q3", 10, 1, 5, label="WDA")], "gemini-2.5-flash-lite")
        self.assertEqual(2, s["calls"]["structured_output_parse_failures"],
                         "WDA la ket qua, khong phai loi parse")

    def test_summary_survives_records_without_a_label(self):
        """Ban ghi cham (judge) mang `judge_verdict` chu khong mang `label`. Vo o
        buoc tong ket la mat sach mot lo cham DA TRA TIEN."""
        row = {"qid": "q1", "repair_attempt": 0, "latency_ms": 10, "error": None,
               "transport_retries": 0, "judge_verdict": "PASS",
               "usage": {"prompt_tokens": 100, "output_tokens": 10,
                         "thoughts_tokens": 0, "cached_tokens": 0, "total_tokens": 110}}
        s = summarise([row], "gemini-2.5-flash-lite")
        self.assertEqual(0, s["calls"]["structured_output_parse_failures"])
        self.assertEqual(1, s["calls"]["successful"])

    def test_pricing_table_has_the_protocol_model(self):
        self.assertIn("gemini-2.5-flash-lite", PRICING)

    def test_arm_b_does_not_pay_twice_for_reused_arm_a_output(self):
        """PROTOCOL muc 7: Arm B DUNG LAI dau ra cua A. Ban ghi attempt-0 la ban chep,
        tinh tien lai la thoi phong chi phi chieu cho main len gap doi."""
        reused = self._rec("q1", 3000, 300, 900)              # chep tu Arm A
        repair = self._rec("q1", 3400, 200, 900, attempt=1)   # luot DUY NHAT tra tien
        s = summarise([reused, repair], "gemini-2.5-flash-lite", billed=[repair])
        self.assertEqual(1, s["cost_usd"]["billed_calls"])
        self.assertAlmostEqual((3400 * 0.10 + 200 * 0.40) / 1e6,
                               s["cost_usd"]["observed_pilot"], places=9)
        self.assertEqual(2, s["calls"]["total"], "van phai dem ca hai luot")


class ResumeTests(unittest.TestCase):
    """Bat bien: sau khi mot dau ra DA TRA TIEN duoc ghi xuong dia, crash khong duoc
    bat sinh lai no. 1.097 luot goi khong the phu thuoc vao mot tien trinh hoan hao."""

    def _write(self, path, rows):
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + chr(10) for r in rows),
                        encoding="utf-8")

    def _row(self, qid, run_id=1, attempt=0):
        return {"qid": qid, "generation_run_id": run_id, "repair_attempt": attempt,
                "output": "{}", "usage": {}, "error": None}

    def test_unit_key_separates_runs_and_repair_attempts(self):
        """Cung qid nhung khac luot / khac lan sua la BA don vi khac nhau."""
        keys = {unit_key(self._row("q1", 1, 0)), unit_key(self._row("q1", 2, 0)),
                unit_key(self._row("q1", 1, 1))}
        self.assertEqual(3, len(keys))

    def test_completed_units_reads_back_what_was_written(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "records.jsonl"
            self._write(f, [self._row("q1"), self._row("q2"), self._row("q1", 2)])
            self.assertEqual({("q1", 1, 0), ("q2", 1, 0), ("q1", 2, 0)},
                             completed_units(f))

    def test_missing_file_means_nothing_done(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(set(), completed_units(Path(d) / "nope.jsonl"))

    def test_a_torn_final_line_is_skipped_not_fatal(self):
        """Crash DANG GHI de lai mot dong cut. Dong do khong phai bang chung rang
        lan goi API da xong -> phai bo qua va sinh lai, khong duoc lam vo file."""
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "records.jsonl"
            self._write(f, [self._row("q1"), self._row("q2")])
            with open(f, "a", encoding="utf-8") as h:
                h.write('{"qid": "q3", "generation_run')      # dong bi cat giua chung
            done = completed_units(f)
            self.assertEqual({("q1", 1, 0), ("q2", 1, 0)}, done)
            self.assertNotIn(("q3", 1, 0), done, "unit cut PHAI duoc sinh lai")

    def test_append_mode_never_overwrites_an_earlier_generation(self):
        """Chay lai mo file bang "a": ban ghi cu phai con nguyen ven."""
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "records.jsonl"
            self._write(f, [self._row("q1")])
            with open(f, "a", encoding="utf-8") as h:
                h.write(json.dumps(self._row("q2"), ensure_ascii=False) + chr(10))
            self.assertEqual({("q1", 1, 0), ("q2", 1, 0)}, completed_units(f))
            self.assertEqual(2, len(f.read_text(encoding="utf-8").strip().split(chr(10))))


class TornWriteResumeTests(unittest.TestCase):
    """Bo qua dong cut khi DOC la chua du: lan append tiep theo se dinh ban ghi moi
    vao ngay sau manh cut, va luot goi API vua tra tien thanh mot dong hong VINH VIEN."""

    def _row(self, qid, run=1, attempt=0):
        return {"qid": qid, "generation_run_id": run, "repair_attempt": attempt}

    def test_end_to_end_torn_write_then_resume_then_append(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "records.jsonl"
            # 1. hai ban ghi hop le
            f.write_text("".join(json.dumps(self._row(q), ensure_ascii=False) + chr(10)
                                 for q in ("q1", "q2")), encoding="utf-8")
            # 2. crash giua chung: nua ban ghi thu ba, KHONG newline
            with open(f, "a", encoding="utf-8") as h:
                h.write('{"qid": "q3", "generation_run')
            # 3. khoi dong lai -> don dep
            dropped = heal_jsonl(f)
            self.assertGreater(dropped, 0, "phai cat bo manh cut")
            # 4. ghi tiep ban ghi thu ba cho tron ven
            with open(f, "a", encoding="utf-8") as h:
                h.write(json.dumps(self._row("q3"), ensure_ascii=False) + chr(10))
            # 5. toan bo file phai parse duoc
            lines = [l for l in f.read_text(encoding="utf-8").split(chr(10)) if l.strip()]
            parsed = [json.loads(l) for l in lines]        # vo o day = that bai
            # 6. dung ba ban ghi, ba khoa hop thanh
            self.assertEqual(3, len(parsed))
            self.assertEqual({("q1", 1, 0), ("q2", 1, 0), ("q3", 1, 0)},
                             completed_units(f))

    def test_heal_leaves_a_well_formed_file_untouched(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "records.jsonl"
            body = json.dumps(self._row("q1"), ensure_ascii=False) + chr(10)
            f.write_text(body, encoding="utf-8")
            self.assertEqual(0, heal_jsonl(f))
            self.assertEqual(body, f.read_text(encoding="utf-8"))

    def test_heal_on_a_file_with_no_newline_at_all_empties_it(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "records.jsonl"
            f.write_text('{"qid": "q1", "gener', encoding="utf-8")
            heal_jsonl(f)
            self.assertEqual("", f.read_text(encoding="utf-8"))
            self.assertEqual(set(), completed_units(f))

    def test_heal_is_a_noop_on_a_missing_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(0, heal_jsonl(Path(d) / "nope.jsonl"))


class ArmBIdentityTests(unittest.TestCase):
    """Mot qid trong subset lap co BA luot sinh. Index theo rieng `qid` bop ba cai
    thanh mot, va Arm B se cham/sua NHAM luot."""

    BASE = [{"qid": "q1", "generation_run_id": 1, "repair_attempt": 0, "output": "A"},
            {"qid": "q1", "generation_run_id": 2, "repair_attempt": 0, "output": "B"},
            {"qid": "q1", "generation_run_id": 3, "repair_attempt": 0, "output": "C"}]

    def test_indexing_by_qid_alone_loses_two_of_three_runs(self):
        collapsed = {r["qid"]: r for r in self.BASE}
        self.assertEqual(1, len(collapsed), "day la hanh vi SAI dang duoc chan")
        self.assertEqual("C", collapsed["q1"]["output"], "last-row-wins")

    def test_composite_key_keeps_every_generation_run(self):
        by_run = {(r["qid"], r["generation_run_id"]): r for r in self.BASE}
        self.assertEqual(3, len(by_run))
        self.assertEqual("A", by_run[("q1", 1)]["output"])
        self.assertEqual("B", by_run[("q1", 2)]["output"])
        self.assertEqual("C", by_run[("q1", 3)]["output"])

    def test_trajectory_identity_also_separates_repair_attempts(self):
        rows = self.BASE + [{"qid": "q1", "generation_run_id": 2, "repair_attempt": 1,
                             "output": "B-sua"}]
        self.assertEqual(4, len({unit_key(r) for r in rows}))


class ArmBTrajectoryResumeTests(unittest.TestCase):
    """`attempt0` co tren dia la CHUA DU de goi mot quy dao Arm B la xong: neu cong
    doi sua thi thieu `attempt1` se lam don vi do bi bo qua VINH VIEN."""

    # Kho gia: DUNG mot passage, trich dan khop nguyen van -> qua het ba cong.
    PASSAGE = {"doc_num": "91/2015/QH13", "article": "3", "heading": "giải thích từ ngữ",
               "text": "Điều 3. Giải thích từ ngữ. Nhà ở là công trình xây dựng để ở.",
               "status_code": "CHL"}
    INDEX = {("91/2015/QH13", "3"): [PASSAGE]}

    def _base(self, qid, run, quote, doc="91/2015/QH13"):
        return {"qid": qid, "generation_run_id": run, "repair_attempt": 0,
                "gold_doc": "91/2015/QH13", "gold_article": "3",
                "heading": "giải thích từ ngữ", "stratum": "none",
                "output": json.dumps({"answer": "x", "related_evidence": [],
                                      "primary_evidence": {"doc_num": doc, "article": "3",
                                                           "quote": quote}}),
                "error": None}

    def test_deliver_trajectory_is_complete_with_attempt0_alone(self):
        clean = self._base("q2", 1, "Nhà ở là công trình xây dựng để ở.")
        self.assertTrue(trajectory_complete(clean, self.INDEX, {("q2", 1, 0)}),
                        "khong can sua -> attempt0 la du, phai skip")

    def test_repair_trajectory_is_incomplete_without_attempt1(self):
        # quote khong co trong than Dieu -> G2 hong -> cong doi sua
        dirty = self._base("q1", 1, "day la mot doan hoan toan khong co trong van ban")
        self.assertFalse(trajectory_complete(dirty, self.INDEX, {("q1", 1, 0)}),
                         "can sua nhung thieu attempt1 -> KHONG duoc coi la xong")

    def test_repair_trajectory_is_complete_once_attempt1_lands(self):
        dirty = self._base("q1", 1, "day la mot doan hoan toan khong co trong van ban")
        self.assertTrue(trajectory_complete(dirty, self.INDEX,
                                            {("q1", 1, 0), ("q1", 1, 1)}))

    def test_nothing_on_disk_is_never_complete(self):
        clean = self._base("q2", 1, "Nhà ở là công trình xây dựng để ở.")
        self.assertFalse(trajectory_complete(clean, self.INDEX, set()))

    def test_completion_is_tracked_per_generation_run(self):
        """run 1 xong khong noi gi ve run 2 cua cung qid."""
        clean1 = self._base("q1", 1, "Nhà ở là công trình xây dựng để ở.")
        clean2 = self._base("q1", 2, "Nhà ở là công trình xây dựng để ở.")
        done = {("q1", 1, 0)}
        self.assertTrue(trajectory_complete(clean1, self.INDEX, done))
        self.assertFalse(trajectory_complete(clean2, self.INDEX, done))

    def test_resume_writes_only_the_missing_attempt(self):
        """Chay tiep mot quy dao do dang khong duoc ghi lai attempt0."""
        rows = [{"qid": "q1", "generation_run_id": 1, "repair_attempt": 0},
                {"qid": "q1", "generation_run_id": 1, "repair_attempt": 1}]
        done = {("q1", 1, 0)}
        fresh = [r for r in rows if unit_key(r) not in done]
        self.assertEqual(1, len(fresh))
        self.assertEqual(1, fresh[0]["repair_attempt"], "chi ghi attempt1 con thieu")


if __name__ == "__main__":
    unittest.main(verbosity=2)
