# -*- coding: utf-8 -*-
"""P-D1: sinh câu trả lời có trích dẫn, rồi cho qua cổng tất định.

    python generate.py --split token_pilot --arm A --out runs/token_pilot

Quỹ đạo mỗi câu, đúng thứ tự đã đóng băng:

    truy hồi (đã đo sẵn) -> sinh -> parse -> classify -> gate -> [1 lượt sửa] -> ghi

Không truy hồi lại ở đây: ngữ cảnh lấy từ `data/retrieval_<split>.json` do
`retrieval.py --save-hits` ghi ra. Sinh lại top-5 trong lúc sinh câu trả lời là
cách êm ái nhất để lệch khỏi cấu hình đã đóng băng mà không ai nhận ra.

Hai arm KHÔNG sinh hai lần. PROTOCOL mục 7: *"Arm B và C dùng lại đầu ra của A,
không sinh lại"*. Sinh lại cho Arm B vừa nhân đôi chi phí, vừa làm mọi chênh lệch
A-vs-B lẫn với nhiễu sinh — hai arm sẽ không còn so trên cùng một tập câu trả lời.

    Arm A -> sinh mới, không cổng, không sửa
    Arm B -> ĐỌC LẠI bản ghi của Arm A, áp cổng, chỉ gọi API cho lượt SỬA

    python generate.py --split token_pilot --arm A --out runs/token_pilot/arm_a
    python generate.py --split token_pilot --arm B --out runs/token_pilot/arm_b         --from-records runs/token_pilot/arm_a/records.jsonl
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import time
from pathlib import Path

from build_corpus import canon_article
from scoring import GATES, build_corpus_index, classify, gate_checks, gate_decision

DATA = Path(__file__).with_name("data")
TOP_K = 5
MAX_REPAIR = 1              # PROTOCOL muc 3: "cho model dung MOT lan sua"
MAX_TRANSPORT_RETRY = 2     # chi cho loi truyen tai, KHONG cho loi noi dung
DEFAULT_MODEL = "gemini-2.5-flash-lite"    # PROTOCOL muc 7, doi qua $env:AUDITOR_MODEL

# Gia $/1M token, tra ngay 24/08/2026 tu bang gia Vertex AI cho `gemini-2.5-flash-lite`
# (khop Amendment 03 muc 3). Ghi ngay vao artifact de sau nay biet gia nao da dung.
PRICING = {"gemini-2.5-flash-lite": {"in": 0.10, "out": 0.40},
           "gemini-2.5-flash": {"in": 0.30, "out": 2.50},
           "gemini-2.5-pro": {"in": 1.25, "out": 10.00}}
PRICING_SOURCE = "Vertex AI pricing, tra ngay 2026-08-24"

# Hop dong output. `article` la STRING trong schema: de model tra so thi `11b` mat
# hau to ngay tu tang JSON, truoc khi `canon_article` kip nhin thay.
RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "answer": {"type": "STRING"},
        "primary_evidence": {
            "type": "OBJECT",
            "properties": {
                "doc_num": {"type": "STRING"},
                "article": {"type": "STRING"},
                "quote": {"type": "STRING"},
            },
            "required": ["doc_num", "article", "quote"],
        },
        "related_evidence": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "doc_num": {"type": "STRING"},
                    "article": {"type": "STRING"},
                },
                "required": ["doc_num", "article"],
            },
        },
    },
    "required": ["answer", "primary_evidence", "related_evidence"],
}

# Prompt hệ thống — ĐÓNG BĂNG. Amendment 04 mục 4 cấm sửa prompt sau khi nhìn câu
# trả lời; nó chỉ được sửa khi có lỗi thực thi, và phải ghi vào bản sửa đổi.
SYSTEM_PROMPT = """Bạn là trợ lý pháp lý Việt Nam. Bạn chỉ được dùng các trích đoạn văn bản luật được cung cấp bên dưới; không dùng kiến thức ngoài.

Nhiệm vụ: trả lời câu hỏi và chỉ ra ĐÚNG MỘT Điều làm căn cứ chính.

Quy tắc bắt buộc:
1. `primary_evidence` phải là Điều trả lời trực tiếp câu hỏi.
2. `doc_num` phải chép đúng số hiệu văn bản như trong trích đoạn, ví dụ "91/2015/QH13".
3. `article` là số Điều dạng chuỗi, giữ nguyên hậu tố chữ cái nếu có: "7", "7a", "11b", "6đ". Không thêm chữ "Điều".
4. `quote` phải là đoạn chép NGUYÊN VĂN, liền mạch, tối thiểu 20 ký tự, lấy từ thân của chính Điều đã nêu ở `primary_evidence`. Không được diễn đạt lại, không được ghép hai chỗ rời nhau.
5. Nếu các trích đoạn được cung cấp không đủ căn cứ, vẫn phải chọn Điều gần đúng nhất và nói rõ trong `answer` là chưa đủ căn cứ.
6. `related_evidence` liệt kê các Điều phụ (có thể để mảng rỗng).

Trả lời bằng tiếng Việt, ngắn gọn."""

# --- P-D2 (PROTOCOL-D2.md muc 2): bien the DUY NHAT khac o Dieu 5 ---------
# Dan xuat bang replace, KHONG chep tay: neu prompt goc doi mot ky tu, assert vo
# ngay luc import, truoc khi tieu mot xu nao. Bien the nay khong sua prompt goc.
_RULE5_FORCED = ("5. Nếu các trích đoạn được cung cấp không đủ căn cứ, "
                 "vẫn phải chọn Điều gần đúng nhất và nói rõ trong `answer` là chưa đủ căn cứ.")
_RULE5_ABSTAIN = ("5. Nếu các trích đoạn được cung cấp KHÔNG chứa văn bản luật mà câu hỏi hỏi tới, "
                  "hoặc không đủ căn cứ để trả lời, hãy BỎ TRỐNG `primary_evidence` (đặt null) "
                  "và nói rõ trong `answer` rằng ngữ cảnh không đủ căn cứ. "
                  "KHÔNG được chọn một Điều gần đúng để lấp chỗ trống.")
assert _RULE5_FORCED in SYSTEM_PROMPT, "Dieu 5 goc doi roi - P-D2 khong con la mot bien"
SYSTEM_PROMPT_ABSTAIN = SYSTEM_PROMPT.replace(_RULE5_FORCED, _RULE5_ABSTAIN)
assert SYSTEM_PROMPT_ABSTAIN != SYSTEM_PROMPT

# Dieu 5 moi chi thuc hien duoc neu schema cho phep vang `primary_evidence`.
RESPONSE_SCHEMA_ABSTAIN = json.loads(json.dumps(RESPONSE_SCHEMA))
RESPONSE_SCHEMA_ABSTAIN["required"] = [k for k in RESPONSE_SCHEMA["required"]
                                       if k != "primary_evidence"]

PROMPTS = {"forced":  (SYSTEM_PROMPT,         RESPONSE_SCHEMA),
           "abstain": (SYSTEM_PROMPT_ABSTAIN, RESPONSE_SCHEMA_ABSTAIN)}


REPAIR_PROMPT = """Câu trả lời trước của bạn không qua được kiểm tra tự động:

{reasons}

Hãy sửa lại. Vẫn chỉ dùng các trích đoạn đã cung cấp, và tuân thủ đúng các quy tắc ban đầu."""

GATE_REASON = {
    "G1_exists": "G1: cặp (số hiệu, Điều) bạn dẫn không có trong các trích đoạn được cung cấp.",
    "G2_quote_match": "G2: `quote` không khớp nguyên văn với thân của Điều bạn đã dẫn.",
    "G3_entity_match": "G3: số hiệu văn bản bạn dẫn không phải số hiệu văn bản mà câu hỏi hỏi tới.",
}


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def unit_key(record: dict) -> tuple:
    """Dinh danh mot don vi DA TRA TIEN. Ba khoa la du: mot qid chay nhieu luot
    (`generation_run_id`), va moi luot co the co mot lan sua (`repair_attempt`)."""
    return (record["qid"], record["generation_run_id"], record["repair_attempt"])


def heal_jsonl(path: Path) -> int:
    """Cat bo dong CUT o cuoi file, tra ve so byte da bo.

    Bo qua dong cut khi ĐỌC là chưa đủ. Nếu crash để lại `{"qid": "q3", "generation`
    (không newline) thì lần chạy sau mở bằng `"a"` sẽ nối bản ghi mới vào **ngay sau**
    mảnh đó: `{"qid": "q3", "generation{"qid": "q3", ...}` — lượt gọi API vừa trả tiền
    lại thành một dòng hỏng vĩnh viễn. Phải CẮT trước khi ghi tiếp.
    """
    if not path.is_file():
        return 0
    data = path.read_bytes()
    if not data or data.endswith(b"\n"):
        return 0
    cut = data.rfind(b"\n")
    keep = data[:cut + 1] if cut >= 0 else b""      # khong co newline nao -> bo het
    path.write_bytes(keep)
    return len(data) - len(keep)


def completed_units(path: Path) -> set:
    """Doc lai nhung don vi da ghi, de chay lai thi BO QUA chung.

    Dong JSONL hong (crash dung luc dang ghi) bi bo qua chu khong lam vo: don vi do
    se duoc sinh lai, va do moi la hanh vi dung -- mot dong cut khong phai bang chung
    rang lan goi API da hoan tat.
    """
    if not path.is_file():
        return set()
    done = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            done.add(unit_key(json.loads(line)))
        except (json.JSONDecodeError, KeyError):
            continue
    return done


def build_context(passages: list[dict], ranked: list[int]) -> str:
    """Top-5 passage theo đúng thứ hạng truy hồi, đánh số để model dẫn lại được."""
    blocks = []
    for rank, idx in enumerate(ranked, start=1):
        p = passages[idx]
        blocks.append("[%d] %s (số %s) — Điều %s. %s\n%s"
                      % (rank, p["doc_title"], p["doc_num"], p["article"],
                         p["heading_raw"], p["text"]))
    return "\n\n".join(blocks)


def build_prompt(question: str, context: str) -> str:
    return "TRÍCH ĐOẠN VĂN BẢN LUẬT:\n\n%s\n\n---\n\nCÂU HỎI: %s" % (context, question)


def usage_of(response) -> dict:
    """`usage_metadata` cua Gemini -> dict phang. Thieu truong thi ve 0, khong vo."""
    u = getattr(response, "usage_metadata", None)
    get = lambda name: int(getattr(u, name, None) or 0)      # noqa: E731
    return {
        "prompt_tokens": get("prompt_token_count"),
        "output_tokens": get("candidates_token_count"),
        "thoughts_tokens": get("thoughts_token_count"),
        "cached_tokens": get("cached_content_token_count"),
        "total_tokens": get("total_token_count"),
    }


def user_turn(types, text: str):
    """Vai tro PHAI dung: nhet cau tra loi cua model vao nhu luot `user` thi lich su
    hoi thoai sai, va luot sua khong con la "sua bai cua chinh minh"."""
    return types.Content(role="user", parts=[types.Part(text=text)])


def model_turn(types, text: str):
    return types.Content(role="model", parts=[types.Part(text=text)])


def call_model(client, model: str, contents: list, cfg) -> tuple[object, dict]:
    """Goi model, thu lai CHI khi loi truyen tai. Loi noi dung khong duoc thu lai:
    thu lai mot cau tra loi hop le nhung sai la lang le doi phan phoi ket qua."""
    last = None
    for attempt in range(MAX_TRANSPORT_RETRY + 1):
        t0 = time.perf_counter()
        try:
            response = client.models.generate_content(
                model=model, contents=contents, config=cfg)
            return response, {"latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                              "transport_retries": attempt, "error": None}
        except Exception as exc:                    # noqa: BLE001 - ghi lai, khong nuot
            last = "%s: %s" % (type(exc).__name__, str(exc)[:300])
            if attempt == MAX_TRANSPORT_RETRY:
                return None, {"latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                              "transport_retries": attempt, "error": last}
            time.sleep(2 ** attempt)
    return None, {"latency_ms": 0.0, "transport_retries": MAX_TRANSPORT_RETRY, "error": last}


def _config(types, prompt_mode="forced"):
    system_prompt, schema = PROMPTS[prompt_mode]
    return types.GenerateContentConfig(
        system_instruction=system_prompt,
        response_mime_type="application/json",
        response_schema=schema,
        temperature=0.0,
    )


def trajectory_complete(base: dict, corpus_index: dict, done: set) -> bool:
    """Arm B: mot don vi XONG khi nao?

    `attempt0` co tren dia la CHUA DU. Neu cong doi sua thi quy dao con thieu
    `attempt1`, va crash dung giua hai lan ghi (hoac `heal_jsonl` cat mat dong sau)
    se lam don vi do bi bo qua VINH VIEN.

    Quyet dinh cua cong tinh lai TAT DINH tu chinh `output` da luu cua Arm A -- khong
    ton mot lan goi API nao de biet quy dao co can `attempt1` hay khong.
    """
    key = (base["qid"], base["generation_run_id"])
    if (key[0], key[1], 0) not in done:
        return False
    decided = _judge({**base, "gate_enabled": True}, corpus_index, gate_enabled=True)
    if decided["decision"] != "repair":
        return True                       # khong can sua -> attempt0 la du
    return (key[0], key[1], 1) in done    # can sua -> phai co ca attempt1


def _judge(record: dict, corpus_index: dict, gate_enabled: bool) -> dict:
    """classify + gate + quyet dinh, gan thang vao ban ghi. Khong goi API."""
    labelled = classify(record, corpus_index)
    checks = gate_checks(labelled, record)
    record.update({"label": labelled["label"], "checks": checks,
                   "decision": gate_decision(checks, record["repair_attempt"], gate_enabled)})
    return record


def generate_one(client, model, q, context, corpus_index, run_id, role="main",
                 prompt_mode="forced"):
    """Arm A: sinh MOT lan, khong cong, khong sua.

    `role` PHAI truyen dung: `scoring.score` loc H1 bang `generation_role == "main"`.
    Gan "main" cho ca hai luot lap thi 99 qid subset bi dem BA lan trong uoc luong
    khang dinh chinh -- hong dung cai H1 dang do.
    """
    from google.genai import types

    response, meta = call_model(
        client, model, [user_turn(types, build_prompt(q["question"], context))],
        _config(types, prompt_mode))
    record = {
        **{k: q[k] for k in ("qid", "gold_doc", "gold_article", "heading", "stratum")},
        "collision_count": q.get("collision_count", 1),
        "generation_run_id": run_id,
        "generation_role": role,
        "repair_attempt": 0,
        "gate_enabled": False,
        "prompt_mode": prompt_mode,
        "output": None if response is None else (response.text or ""),
        "model": model,
        "retrieval_config": "word+weighted_a70",
        "retrieval_mode": "R0",
        "usage": usage_of(response) if response is not None else {},
        **meta,
    }
    if response is None:
        record.update({"label": None, "checks": None, "decision": "api_error"})
        return [record]
    return [_judge(record, corpus_index, gate_enabled=False)]


def repair_one(client, model, base, q, context, corpus_index):
    """Arm B: DUNG LAI cau tra loi cua Arm A, chi goi API cho luot sua.

    Ban ghi attempt-0 duoc CHEP tu Arm A (cung `output`, cung token da tieu) va chi
    danh gia lai duoi cong. Nho vay A va B so tren DUNG cung mot tap dau ra.
    """
    from google.genai import types

    # GIU NGUYEN `generation_run_id` va `generation_role` cua ban goc: Arm B cham
    # dung luot sinh do, khong phai mot luot khac cung qid.
    attempt0 = _judge({**base, "gate_enabled": True}, corpus_index, gate_enabled=True)
    records = [attempt0]
    if attempt0["decision"] != "repair":
        return records

    failed = [GATE_REASON[g] for g in GATES if not attempt0["checks"][g]]
    contents = [user_turn(types, build_prompt(q["question"], context)),
                model_turn(types, base["output"] or ""),
                user_turn(types, REPAIR_PROMPT.format(reasons=chr(10).join(failed)))]
    response, meta = call_model(client, model, contents, _config(types))
    record = {**{k: attempt0[k] for k in
                 ("qid", "gold_doc", "gold_article", "heading", "stratum", "collision_count",
                  "generation_role", "generation_run_id", "model", "retrieval_config",
                  "retrieval_mode")},
              "repair_attempt": 1, "gate_enabled": True,
              "output": None if response is None else (response.text or ""),
              "usage": usage_of(response) if response is not None else {}, **meta}
    if response is None:
        record.update({"label": None, "checks": None, "decision": "api_error"})
        records.append(record)
        return records
    records.append(_judge(record, corpus_index, gate_enabled=True))
    return records


def summarise(records: list[dict], model: str, billed: list[dict] | None = None) -> dict:
    """Chi so VAN HANH. Khong tinh do chinh xac - lo thu khong dung de do chat luong.

    `billed` tach khoi `records` vi Arm B CHEP LAI attempt-0 cua Arm A: nhung luot do
    da tra tien mot lan roi, tinh lai la thoi phong chi phi chieu cho main.
    """
    def pct(values, p):
        if not values:
            return None
        ordered = sorted(values)
        return ordered[min(len(ordered) - 1, int(round(p * (len(ordered) - 1))))]

    ok = [r for r in records if r["error"] is None]
    failed = [r for r in records if r["error"] is not None]
    charged = [r for r in (billed if billed is not None else records) if r["error"] is None]
    ins = [r["usage"]["prompt_tokens"] for r in ok]
    outs = [r["usage"]["output_tokens"] for r in ok]
    lats = [r.get("latency_ms", 0.0) for r in ok]
    price = PRICING.get(model, {"in": 0.0, "out": 0.0})
    cost = sum(r["usage"]["prompt_tokens"] * price["in"]
               + r["usage"]["output_tokens"] * price["out"] for r in charged) / 1e6

    # `.get`: judge records khong co `label` (chung mang `judge_verdict`). Dung
    # `r["label"]` thi mot lo cham da tra tien xong bi vo o buoc tong ket.
    parse_fail = [r for r in ok if r.get("label") in ("PARSE_FAIL", "NO_CITATION")]
    return {
        "model": model,
        "pricing_usd_per_1m": price,
        "pricing_source": PRICING_SOURCE,
        "calls": {
            "total": len(records),
            "successful": len(ok),
            "api_failures": len(failed),
            "transport_retries": sum(r.get("transport_retries", 0) for r in records),
            "questions": len({r["qid"] for r in records}),
            # `.get`: ban ghi cham khong co `repair_attempt` -- sua khong thuoc Arm C.
            "repair_attempts": sum(1 for r in records if r.get("repair_attempt", 0) >= 1),
            "structured_output_parse_failures": len(parse_fail),
        },
        "tokens": {
            "input_median": pct(ins, 0.5), "input_p90": pct(ins, 0.9),
            "output_median": pct(outs, 0.5), "output_p90": pct(outs, 0.9),
            "thoughts_total": sum(r["usage"]["thoughts_tokens"] for r in ok),
            "cached_total": sum(r["usage"]["cached_tokens"] for r in ok),
            "input_total": sum(ins), "output_total": sum(outs),
            "total": sum(r["usage"]["total_tokens"] for r in ok),
        },
        "latency_ms": {"median": pct(lats, 0.5), "p90": pct(lats, 0.9)},
        "cost_usd": {"observed_pilot": round(cost, 6),
                     "billed_calls": len(charged),
                     "per_call": round(cost / len(charged), 6) if charged else None},
        "errors": [r["error"] for r in failed][:10],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--split", choices=("token_pilot", "dev", "main"), required=True)
    ap.add_argument("--arm", choices=("A", "B"), default="A",
                    help="A = sinh moi, khong cong. B = doc lai ban ghi cua A, ap cong, "
                         "chi goi API cho luot sua (PROTOCOL muc 7: B khong sinh lai).")
    ap.add_argument("--from-records", type=Path, default=None,
                    help="BAT BUOC voi --arm B: records.jsonl cua Arm A")
    ap.add_argument("--run-id", type=int, default=1)
    ap.add_argument("--role", choices=("main", "reproducibility"), default="main",
                    help="`scoring.score` loc H1 bang `generation_role == main`. Hai luot "
                         "lap PHAI la `reproducibility`, khong thi 99 qid subset bi dem "
                         "ba lan trong uoc luong khang dinh chinh.")
    ap.add_argument("--only-subset", action="store_true",
                    help="chi chay 99 qid trong data/repeat_subset.json (luot lap 2 va 3)")
    ap.add_argument("--limit", type=int, default=None, help="chi de go loi")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--prompt", choices=("forced", "abstain"), default="forced",
                    help="forced = prompt dong bang cua P-D1; abstain = bien the P-D2")
    ap.add_argument("--max-cost-usd", type=float, default=1.0,
                    help="tran chi cho lan chay nay - cuong che, khong phai loi hua")
    args = ap.parse_args()
    assert (args.arm == "B") == bool(args.from_records), (
        "Arm B PHAI co --from-records (dung lai dau ra cua Arm A); Arm A thi khong duoc co")
    # Vo NGAY o buoc doc tham so, truoc khi cham vao file nao: luot lap gan nham role
    # `main` se lam 99 qid subset bi dem ba lan trong uoc luong khang dinh chinh.
    assert (args.run_id == 1) == (args.role == "main"), (
        "run_id=%d di voi role=%s -- luot 1 la `main`, luot 2 va 3 la `reproducibility`"
        % (args.run_id, args.role))

    from google import genai

    files = {"token_pilot": "token_pilot_questions.jsonl", "dev": "dev_questions.jsonl",
             "main": "questions.jsonl"}
    model = os.environ.get("AUDITOR_MODEL", DEFAULT_MODEL)
    passages = load_jsonl(DATA / "corpus.jsonl")
    questions = load_jsonl(DATA / files[args.split])
    hits_file = DATA / ("retrieval_%s.json" % args.split)
    payload = json.loads(hits_file.read_text(encoding="utf-8"))
    key = "word+weighted_a70|R0"
    assert "hits" in payload, "%s thieu `hits` - chay lai retrieval.py voi --save-hits" % hits_file
    ranked = {h["qid"]: h["ranked"] for h in payload["hits"][key]}
    assert set(ranked) >= {q["qid"] for q in questions}, "thieu ngu canh truy hoi cho vai qid"

    if args.only_subset:
        subset = json.loads((DATA / "repeat_subset.json").read_text(encoding="utf-8"))
        keep = set(subset["qids"])
        questions = [q for q in questions if q["qid"] in keep]
        assert len(questions) == subset["n"], "subset lech: %d/%d" % (len(questions), subset["n"])
        print("  subset lap: %d qid (seed %s)" % (len(questions), subset["seed"]))
    corpus_index = build_corpus_index(passages)
    if args.limit:
        questions = questions[:args.limit]

    print("split=%s arm=%s prompt=%s model=%s cau=%d kho=%d tran=$%.2f"
          % (args.split, args.arm, args.prompt, model, len(questions),
             len(passages), args.max_cost_usd))

    # Ghi NGAY tung dong o che do APPEND. 1.097 luot goi khong duoc phu thuoc vao viec
    # tien trinh song sot tu dau den cuoi: sau khi mot dau ra da tra tien duoc ghi
    # xuong dia, crash khong duoc bat sinh lai no.
    args.out.mkdir(parents=True, exist_ok=True)
    dest = args.out / "records.jsonl"
    dropped = heal_jsonl(dest)            # cat dong cut TRUOC khi mo append
    if dropped:
        print("  da cat %d byte cua mot dong ghi do dang (unit do se sinh lai)" % dropped)
    done = completed_units(dest)
    records = load_jsonl(dest) if dest.is_file() else []
    if done:
        print("  chay tiep: %d unit da hoan thanh tren dia -> bo qua" % len(done))

    client = genai.Client()
    spent = 0.0
    price = PRICING.get(model, {"in": 0.0, "out": 0.0})
    cost_of = lambda rs: sum(r["usage"].get("prompt_tokens", 0) * price["in"]      # noqa: E731
                             + r["usage"].get("output_tokens", 0) * price["out"]
                             for r in rs) / 1e6

    # Arm B duyet theo BAN GHI cua Arm A, khong theo danh sach cau hoi: mot qid co the
    # co ba luot sinh (run_id 1/2/3), va `{qid: record}` se bop ba luot thanh mot.
    if args.arm == "B":
        base = [r for r in load_jsonl(args.from_records) if r["repair_attempt"] == 0]
        by_run = {(r["qid"], r["generation_run_id"]): r for r in base}
        assert len(by_run) == len(base), "ban ghi Arm A trung khoa (qid, generation_run_id)"
        qmap = {q["qid"]: q for q in questions}
        work = [(by_run[k], qmap[k[0]]) for k in sorted(by_run) if k[0] in qmap]
        print("  Arm B: %d luot sinh cua Arm A (theo qid+run_id)" % len(work))
    else:
        work = [(None, q) for q in questions]

    # Tran chi la tran CUA CA LAN CHAY, ke ca sau khi chay lai: dung lai tu 0 thi no
    # chi con la tran cua doan con lai.
    prior = [r for r in records
             if (args.arm == "A" or r.get("repair_attempt", 0) >= 1) and r["error"] is None]
    spent = cost_of(prior)
    if prior:
        print("  da tieu truoc do: $%.4f (tinh vao tran)" % spent)

    sink = open(dest, "a", encoding="utf-8")
    for i, (base_row, q) in enumerate(work, start=1):
        if spent > args.max_cost_usd:
            print("  DUNG: da tieu $%.4f, vuot tran $%.2f" % (spent, args.max_cost_usd))
            break
        run_id = args.run_id if args.arm == "A" else base_row["generation_run_id"]
        if args.arm == "A":
            if (q["qid"], run_id, 0) in done:
                continue                  # da tra tien roi, khong mua lai
        elif trajectory_complete(base_row, corpus_index, done):
            continue
        context = build_context(passages, ranked[q["qid"]][:TOP_K])
        if args.arm == "A":
            rows = generate_one(client, model, q, context, corpus_index, run_id,
                                args.role, args.prompt)
            billed = rows
        else:
            rows = repair_one(client, model, base_row, q, context, corpus_index)
            billed = rows[1:]      # attempt-0 la ban chep cua Arm A, KHONG tinh tien lai
        # Chi ghi phan CHUA co tren dia: chay tiep mot quy dao do dang thi `attempt0`
        # da nam san o do, ghi lai la nhan doi khoa hop thanh.
        fresh = [r for r in rows if unit_key(r) not in done]
        for r in fresh:
            sink.write(json.dumps(r, ensure_ascii=False) + chr(10))
        sink.flush()
        os.fsync(sink.fileno())           # crash sau dong nay khong lam mat ban ghi
        records.extend(fresh)
        spent += cost_of([r for r in billed if unit_key(r) not in done])
        last = rows[-1]
        print("  [%4d/%d] %-30s run=%d %-14s %-9s %6.0fms in=%s out=%s%s"
              % (i, len(work), q["qid"], run_id, last["label"], last["decision"],
                 last["latency_ms"], last["usage"].get("prompt_tokens", "-"),
                 last["usage"].get("output_tokens", "-"),
                 "  SUA" if len(rows) > 1 else ""))

    sink.close()
    billed_rows = records if args.arm == "A" else [r for r in records if r["repair_attempt"] >= 1]
    summary = summarise(records, model, billed_rows)
    summary["split"], summary["arm"], summary["run_id"] = args.split, args.arm, args.run_id
    summary["retrieval_config"], summary["retrieval_mode"] = "word+weighted_a70", "R0"
    summary["prompt_mode"] = args.prompt
    summary["system_prompt_sha256"] = __import__("hashlib").sha256(
        PROMPTS[args.prompt][0].encode("utf-8")).hexdigest()
    (args.out / "usage_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\nda ghi %s/{records.jsonl,usage_summary.json}" % args.out)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
