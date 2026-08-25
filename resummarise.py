# -*- coding: utf-8 -*-
"""Dung lai ban tong ket TU BAN GHI DA LUU. Khong goi API.

    python resummarise.py runs/token_pilot/judge_c1 c1_generic

Ton tai vi ban ghi la thu da tra tien, con ban tong ket thi tinh lai bao nhieu
lan cung duoc. Mot loi o buoc tong ket khong duoc bat mua lai mot lo cham.
"""
import collections, json, sys
from pathlib import Path

from generate import PRICING_SOURCE, summarise

out = Path(sys.argv[1])
judge_type = sys.argv[2] if len(sys.argv) > 2 else None
rows = [json.loads(x) for x in (out / "judge_records.jsonl").read_text(
    encoding="utf-8").splitlines() if x]
model = rows[0]["model"]

# Nhom theo (qid, generation_run_id), KHONG phai rieng qid: subset lap co ba luot
# SINH khac nhau cho cung mot qid.
by_unit = collections.defaultdict(set)
for x in rows:
    by_unit[(x["qid"], x["generation_run_id"])].add(x["judge_verdict"])
unstable = sorted(by_unit)
unstable = [k for k in unstable if len(by_unit[k]) > 1]

summary = summarise(rows, model)
summary.update({
    "judge_type": judge_type or rows[0]["judge_type"],
    "judge_runs": len({x["judge_run_id"] for x in rows}),
    "pricing_source": PRICING_SOURCE,
    "verdicts": dict(collections.Counter(x["judge_verdict"] for x in rows)),
    "parse_failures": sum(1 for x in rows if not x["judge_parse_ok"]),
    "unstable_qids": {"n": len(unstable), "of": len(by_unit), "units": [list(k) for k in unstable]},
})
(out / "judge_summary.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: summary[k] for k in
                  ("calls", "tokens", "latency_ms", "cost_usd", "verdicts",
                   "parse_failures", "unstable_qids")}, ensure_ascii=False, indent=2))
