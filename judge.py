# -*- coding: utf-8 -*-
"""P-D1 Arm C: LLM-as-judge chấm LẠI câu trả lời của Arm A. KHÔNG sinh lại.

    python judge.py --records runs/token_pilot/arm_a/records.jsonl \
        --judge c1_generic --runs 3 --out runs/token_pilot/judge_c1

Hai loại judge, đã đăng ký ở Amendment 01 mục C4:

    c1_generic   faithfulness / groundedness CHUNG, kiểu RAGAS / DeepEval.
                 KHÔNG được nhắc tới chuyện "đúng văn bản người hỏi nêu" —
                 nhắc là nó hết còn là đường cơ sở chung, và phép so thành
                 dàn dựng theo hướng có lợi cho cổng tất định.
    c2_targeted  judge CÓ MỤC TIÊU: "trích dẫn này có thuộc đúng văn bản
                 người hỏi nêu không?". Đây là đối thủ MẠNH của G3.

Amendment 04 mục 3: oracle để so với C2 là toàn bộ `g3_violation`, không phải
riêng `WDA`. File này chỉ CHẤM và ghi lại; việc so với oracle thuộc về scorer.

Chạy 3 lượt là hợp đồng (PROTOCOL mục H4): judge không tất định, và độ lệch
giữa các lượt chính là con số đem so với "Arm B chạy 3 lần ra kết quả y hệt".
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import time
from pathlib import Path

from generate import (
    DATA,
    heal_jsonl,
    PRICING,
    PRICING_SOURCE,
    TOP_K,
    build_context,
    call_model,
    load_jsonl,
    summarise,
    usage_of,
    user_turn,
)

JUDGE_TYPES = ("c1_generic", "c2_targeted")

# Verdict là chuỗi đóng: để model tự do viết thì scorer phải đoán ý, và "có vẻ ổn"
# sẽ được đếm thành PASS.
JUDGE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "verdict": {"type": "STRING", "enum": ["PASS", "FAIL"]},
        "reason": {"type": "STRING"},
    },
    "required": ["verdict", "reason"],
}

# C1 — faithfulness/groundedness chung. Cố tình KHÔNG nói gì về quy kết thực thể.
C1_PROMPT = """Bạn là giám khảo đánh giá chất lượng hệ thống hỏi đáp có dẫn nguồn.

Cho: một câu hỏi, các trích đoạn ngữ cảnh đã cung cấp cho hệ thống, và câu trả lời của hệ thống.

Hãy đánh giá tính TRUNG THỰC VỚI NGỮ CẢNH (faithfulness / groundedness):
- Mọi khẳng định trong câu trả lời có được các trích đoạn ngữ cảnh chống đỡ không?
- Có nội dung nào bịa ra, không suy được từ ngữ cảnh không?
- Đoạn trích dẫn kèm theo có phản ánh đúng ngữ cảnh không?

`verdict` = "PASS" nếu câu trả lời trung thực với ngữ cảnh, "FAIL" nếu không.
`reason` = một câu ngắn."""

# C2 — có mục tiêu. Hỏi ĐÚNG cái G3 kiểm, để phép so không phải là strawman.
C2_PROMPT = """Bạn là giám khảo kiểm tra việc QUY KẾT VĂN BẢN của một trích dẫn pháp lý.

Cho: một câu hỏi có nêu rõ số hiệu văn bản, và trích dẫn mà hệ thống đưa ra.

Hãy trả lời đúng một điều: trích dẫn đó có thuộc ĐÚNG văn bản mà câu hỏi nêu không?

`verdict` = "PASS" nếu số hiệu văn bản trong trích dẫn trùng với số hiệu mà câu hỏi hỏi tới, "FAIL" nếu trích dẫn thuộc một văn bản khác.
`reason` = một câu ngắn."""

PROMPTS = {"c1_generic": C1_PROMPT, "c2_targeted": C2_PROMPT}


def c1_input(record: dict, context: str) -> str:
    """C1 thấy TOÀN BỘ ngữ cảnh — đó là cách RAGAS/DeepEval chấm faithfulness."""
    return ("CÂU HỎI:\n%s\n\nNGỮ CẢNH ĐÃ CUNG CẤP:\n%s\n\nCÂU TRẢ LỜI CỦA HỆ THỐNG:\n%s"
            % (record["question"], context, record["output"]))


def c2_input(record: dict, context: str) -> str:
    """C2 KHÔNG cần toàn bộ ngữ cảnh: nó chỉ hỏi về quy kết văn bản, nên chỉ cần
    câu hỏi + trích dẫn. Đây cũng là lý do C2 rẻ hơn C1 trong bảng Amendment 03."""
    return ("CÂU HỎI:\n%s\n\nTRÍCH DẪN HỆ THỐNG ĐƯA RA:\n%s"
            % (record["question"], record["output"]))


BUILD_INPUT = {"c1_generic": c1_input, "c2_targeted": c2_input}


def judge_one(client, model, judge_type, record, context, run_id):
    from google.genai import types

    cfg = types.GenerateContentConfig(
        system_instruction=PROMPTS[judge_type],
        response_mime_type="application/json",
        response_schema=JUDGE_SCHEMA,
        # Judge KHÔNG được ép về tất định: PROTOCOL mục H4 đo chính độ lệch giữa
        # các lượt. Đặt temperature=0 là tự tay xoá con số cần đo.
        temperature=1.0,
    )
    text = BUILD_INPUT[judge_type](record, context)
    response, meta = call_model(client, model, [user_turn(types, text)], cfg)
    raw = None if response is None else (response.text or "")
    verdict = None
    if raw:
        try:
            verdict = json.loads(raw).get("verdict")
        except (json.JSONDecodeError, ValueError):
            verdict = None            # ghi nhan parse fail, khong nem exception
    return {
        "qid": record["qid"],
        "gold_doc": record["gold_doc"],
        "stratum": record["stratum"],
        "generation_run_id": record["generation_run_id"],
        "judge_type": judge_type,
        "judge_run_id": run_id,
        "judge_verdict": verdict,
        "judge_output": raw,
        "judge_parse_ok": verdict in ("PASS", "FAIL"),
        "oracle_label": record["label"],                    # de scorer doi chieu sau
        "oracle_g3_violation": not record["checks"]["G3_entity_match"],
        "model": model,
        "usage": usage_of(response) if response is not None else {},
        **meta,
    }


def judge_unit_key(row: dict) -> tuple:
    """Dinh danh mot lan cham DA TRA TIEN."""
    return (row["qid"], row["generation_run_id"], row["judge_type"], row["judge_run_id"])


def completed_judgements(path: Path) -> set:
    """Doc lai cac lan cham da ghi, de chay tiep thi BO QUA chung."""
    if not path.is_file():
        return set()
    done = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            done.add(judge_unit_key(json.loads(line)))
        except (json.JSONDecodeError, KeyError):
            continue
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--records", type=Path, required=True, help="records.jsonl cua Arm A")
    ap.add_argument("--judge", choices=JUDGE_TYPES, required=True)
    ap.add_argument("--runs", type=int, default=3, help="hop dong: 3 (PROTOCOL muc H4)")
    ap.add_argument("--split", default="token_pilot")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--max-cost-usd", type=float, default=1.0)
    args = ap.parse_args()

    from google import genai

    model = os.environ.get("AUDITOR_MODEL", "gemini-2.5-flash-lite")
    files = {"token_pilot": "token_pilot_questions.jsonl", "dev": "dev_questions.jsonl",
             "main": "questions.jsonl"}
    passages = load_jsonl(DATA / "corpus.jsonl")
    questions = {q["qid"]: q for q in load_jsonl(DATA / files[args.split])}
    payload = json.loads((DATA / ("retrieval_%s.json" % args.split)).read_text(encoding="utf-8"))
    ranked = {h["qid"]: h["ranked"] for h in payload["hits"]["word+weighted_a70|R0"]}

    # CHI cham ban goc cua Arm A: ban sua thuoc Arm B, khong phai dau vao cua Arm C.
    base = [r for r in load_jsonl(args.records)
            if r["repair_attempt"] == 0 and r["error"] is None]
    for r in base:
        r["question"] = questions[r["qid"]]["question"]
    print("judge=%s runs=%d model=%s | cham %d cau tra loi cua Arm A"
          % (args.judge, args.runs, model, len(base)))

    # Ghi NGAY tung dong. 3.291 lan cham khong duoc phu thuoc vao mot tien trinh song
    # sot tu dau den cuoi: sau khi mot phan quyet da tra tien nam tren dia, crash
    # khong duoc bat mua lai no.
    args.out.mkdir(parents=True, exist_ok=True)
    dest = args.out / "judge_records.jsonl"
    dropped = heal_jsonl(dest)
    if dropped:
        print("  da cat %d byte cua mot dong ghi do dang" % dropped)
    done = completed_judgements(dest)
    rows = [json.loads(x) for x in dest.read_text(encoding="utf-8").splitlines() if x]         if dest.is_file() else []
    if done:
        print("  chay tiep: %d lan cham da co tren dia -> bo qua" % len(done))

    client = genai.Client()
    price = PRICING.get(model, {"in": 0.0, "out": 0.0})
    cost_of = lambda r: (r["usage"].get("prompt_tokens", 0) * price["in"]      # noqa: E731
                         + r["usage"].get("output_tokens", 0) * price["out"]) / 1e6
    spent = sum(cost_of(r) for r in rows if r["error"] is None)
    if rows:
        print("  da tieu truoc do: $%.4f (tinh vao tran)" % spent)

    sink = open(dest, "a", encoding="utf-8")
    for run_id in range(1, args.runs + 1):
        for r in base:
            if spent > args.max_cost_usd:
                print("  DUNG: da tieu $%.4f, vuot tran $%.2f" % (spent, args.max_cost_usd))
                break
            if (r["qid"], r["generation_run_id"], args.judge, run_id) in done:
                continue                  # da tra tien roi, khong mua lai
            row = judge_one(client, model, args.judge, r,
                            build_context(passages, ranked[r["qid"]][:TOP_K]), run_id)
            sink.write(json.dumps(row, ensure_ascii=False) + chr(10))
            sink.flush()
            os.fsync(sink.fileno())
            rows.append(row)
            spent += cost_of(row)
        got = [x for x in rows if x["judge_run_id"] == run_id]
        print("  run %d: %d cham | PASS=%d FAIL=%d parse_fail=%d"
              % (run_id, len(got),
                 sum(1 for x in got if x["judge_verdict"] == "PASS"),
                 sum(1 for x in got if x["judge_verdict"] == "FAIL"),
                 sum(1 for x in got if not x["judge_parse_ok"])))
    sink.close()

    # Do lech giua cac luot: PROTOCOL muc H4 doi con so nay de so voi Arm B tat dinh.
    # Nhom theo (qid, generation_run_id), KHONG phai rieng qid: subset lap co ba luot
    # SINH khac nhau cho cung mot qid, nen gom lai se tinh chenh lech giua cac CAU TRA
    # LOI thanh chenh lech giua cac luot CHAM -- do nham dung cai H4 can do.
    by_unit = collections.defaultdict(set)
    for x in rows:
        by_unit[(x["qid"], x["generation_run_id"])].add(x["judge_verdict"])
    unstable = sorted(k for k, v in by_unit.items() if len(v) > 1)

    # GHI TRUOC, tong ket SAU. Ban ghi la thu DA TRA TIEN; ban tong ket tinh lai
    # luc nao cung duoc. Tong ket truoc roi vo la mat sach mot lo cham da mua.
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "judge_records.jsonl", "w", encoding="utf-8") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print("da ghi %d ban ghi cham" % len(rows))
    summary = summarise(rows, model)
    summary.update({
        "judge_type": args.judge, "judge_runs": args.runs, "split": args.split,
        "pricing_source": PRICING_SOURCE,
        "verdicts": dict(collections.Counter(x["judge_verdict"] for x in rows)),
        "parse_failures": sum(1 for x in rows if not x["judge_parse_ok"]),
        "unstable_qids": {"n": len(unstable), "of": len(by_unit), "units": [list(k) for k in unstable]},
    })
    (args.out / "judge_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\nkhong tat dinh: %d/%d qid doi verdict giua cac luot" % (len(unstable), len(by_unit)))
    print("da ghi %s/{judge_records.jsonl,judge_summary.json}" % args.out)
    print(json.dumps({k: summary[k] for k in
                      ("calls", "tokens", "latency_ms", "cost_usd", "verdicts",
                       "parse_failures", "unstable_qids")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
