# P-D1 — Bản sửa đổi 06: lô thử token, và hợp đồng judge của Arm C

**Soạn:** 24/08/2026 · **Trạng thái thí nghiệm:** *lô thử 20 câu held-out đã chạy;
lô khẳng định chính 899 câu CHƯA chạy.*

Bản sửa đổi này **không** thay đổi giả thuyết, cỡ mẫu, cấu hình truy hồi, hay phân
tầng. Nó chỉ: (1) thay ba **giả định** token của Amendment 03 mục 3 bằng **số đo**,
và (2) ghi lại hợp đồng judge đã được triển khai.

**Số tiền đăng ký trước ở Amendment 03 KHÔNG bị viết lại.** Bảng dưới đặt hai cột
cạnh nhau đúng như nguyên tắc "đăng ký trước rồi mới đo".

---

## 1. Ba giả định token — kết quả

Amendment 03 mục 3 ghi ba con số là **giả định phải kiểm bằng lô thử**:
`TOK_SYSTEM=300`, `TOK_ANSWER=400`, `TOK_JUDGE_OUT=150`.

| đại lượng | đăng ký trước | **đo được (median)** | p90 | phán quyết |
|---|---|---|---|---|
| ngữ cảnh sinh (input) | 3 153 | **1 997** | 2 978 | **quá cao 37%** |
| `TOK_ANSWER` (output) | 400 | **428** | 908 | **đúng** (+7%) |
| `TOK_JUDGE_OUT` — C1 | 150 | **65** | 96 | **quá cao 2,3×** |
| `TOK_JUDGE_OUT` — C2 | 150 | **49** | 61 | **quá cao 3,1×** |

**`TOK_SYSTEM` không đo tách được.** Gemini gộp system instruction và ngữ cảnh vào
một `prompt_token_count` duy nhất; không có trường tách riêng. Con số 300 vì thế
**không xác nhận được cũng không bác bỏ được** — nó chỉ tồn tại bên trong cột "ngữ
cảnh sinh" ở trên. Prompt hệ thống đang dùng dài 903 ký tự (458 token `cl100k`),
nhưng chính lô thử này cho thấy `cl100k` **đếm dư** với tiếng Việt, nên không được
dùng con số đó để suy ngược.

**Vì sao ước lượng đầu vào cao:** `TOK_PASSAGE=554` được đo bằng `cl100k_base` như
một proxy (Amendment 04 mục 4 đã cảnh báo). Tokenizer của Gemini xử lý tiếng Việt
tiết kiệm hơn `cl100k`, vốn được huấn luyện chủ yếu trên tiếng Anh.

---

## 2. Ngân sách: đăng ký trước → đo được

| khoản | lượt | $/lượt (đo) | **chiếu** | A03 đăng ký |
|---|---|---|---|---|
| sinh câu trả lời | 1 097 | 0,000371 | **$0,4069** | $0,522 |
| sửa sau khi bị chặn | 165 | 0,000439 | **$0,0724** | $0,116 |
| judge C1 (chung), 3 lần | 3 291 | 0,000253 | **$0,8316** | $1,368 |
| judge C2 (có mục tiêu), 3 lần | 1 320 | 0,000083 | **$0,1101** | $0,256 |
| **TỔNG** | | | **$1,4210** | **$2,262** |

**Trần $12 giữ nguyên** và không bị đụng tới: chiếu mới dùng **11,8%** trần.

Ghi chú về từng con số:

* **1 097 lượt sinh** = 899 (lô chính, sau Amendment 05) + 99×2 (subset lặp). Amendment
  03 ghi 1 098 khi lô chính còn 900 câu.
* **165 lượt sửa** suy từ tỷ lệ vi phạm cổng **15%** quan sát ở lô thử (3/20). Đây là
  con số **của 20 câu held-out**, không phải ước lượng cho lô chính — tỷ lệ thật chỉ
  biết sau khi lô chính chạy. Amendment 03 giả định 20%.
* **1 320 lượt C2** giữ nguyên con số đăng ký trước. Phạm vi C2 là "toàn bộ ca `WDA` +
  nhóm chứng sạch ghép cặp" (Amendment 02 mục 7), mà số ca `WDA` **chưa biết** trước
  khi lô chính chạy. Lô thử có **0 ca `WDA`**, và 0/20 **không** được dùng để chiếu.
* **Chiếu là CẬN TRÊN.** C1 nhận **69 148 token cache ngầm** trong lô thử (ngữ cảnh
  dùng chung giữa các lượt chấm); phép tính trên vẫn tính đủ giá đầu vào cho mọi token.

---

## 3. Hợp đồng judge của Arm C — đã triển khai

Hợp đồng này **đã được đăng ký trước** ở Amendment 01 mục C4, Amendment 02 mục 7 và
Amendment 04 mục 3. `judge.py` triển khai đúng như vậy, không thêm bớt.

| | C1 | C2 |
|---|---|---|
| `judge_type` | `c1_generic` | `c2_targeted` |
| câu hỏi đặt ra | faithfulness / groundedness chung, kiểu RAGAS · DeepEval | *"trích dẫn này có thuộc **đúng văn bản** người hỏi nêu không?"* |
| đầu vào | câu hỏi + **toàn bộ ngữ cảnh top-5** + câu trả lời | câu hỏi + trích dẫn (**không** ngữ cảnh) |
| số lượt | 3 | 3 |
| oracle đem so | — | **`g3_violation`** (Amendment 04 mục 3), `WDA` báo riêng như một lát cắt |

**C1 bị cố ý giữ "mù" về quy kết thực thể.** Prompt của C1 không được nhắc tới số hiệu
văn bản; nhắc là nó hết còn là đường cơ sở chung và phép so thành dàn dựng có lợi cho
cổng tất định. Có phép kiểm tự động canh điều này
(`test_c1_never_mentions_document_attribution`).

**C2 rẻ hơn C1 vì nó không cần ngữ cảnh** — đúng như bảng ngân sách Amendment 03 đã
dự liệu (đo được: 638 vs 2 267 token đầu vào).

**Judge KHÔNG được ép `temperature=0`.** PROTOCOL mục H4 đo **chính** độ lệch giữa các
lượt chấm, để đem so với "Arm B chạy 3 lần cho kết quả y hệt". Ép tất định là tự tay
xoá con số cần đo. Có phép kiểm canh điều này.

### 3.1 Độ lệch giữa các lượt — quan sát vận hành

| | C1 | C2 |
|---|---|---|
| lượt chấm | 60 (20 × 3) | 60 (20 × 3) |
| `qid` đổi phán quyết giữa các lượt | **1/20** | **1/20** |

Con số này **chỉ là quan sát vận hành trên 20 câu held-out**: nó chứng minh đường ống
đo được độ lệch, **không** phải kết quả của H4. Kết quả H4 thuộc về lô chính 899 câu.

---

## 4. Những gì lô thử **không** được dùng để làm

Amendment 04 mục 4 đã cấm; nhắc lại vì lô thử nay đã có phán quyết của judge trong tay:

* **Không** sửa prompt sinh, prompt sửa, hay prompt judge theo phán quyết quan sát được.
* **Không** đổi truy hồi, model, cỡ mẫu, phân tầng, hay giả thuyết.
* **Không** dùng tỷ lệ `PASS`/`FAIL` của judge ở lô thử làm kết quả sơ bộ của H4.

Ba lỗi được sửa trong Stage A/B đều là **lỗi thực thi**, không phải điều chỉnh theo kết
quả: Arm B sinh lại thay vì dùng lại đầu ra Arm A (sai hợp đồng PROTOCOL mục 7); lượt
sửa gán nhầm vai `user` cho câu trả lời của chính model; và bước tổng kết vỡ trên bản
ghi thiếu khoá, làm mất một lô chấm đã trả tiền (nay **ghi bản ghi trước, tổng kết sau**).

---

## 5. Việc tiếp theo

```
bản sửa đổi này
  → truy hồi MAIN 899 ĐÚNG MỘT LẦN
  → sinh câu trả lời Arm A (1.097 lượt)
  → Arm B: áp cổng lên chính đầu ra đó + tối đa 1 lượt sửa
  → Arm C: C1 ×3, C2 ×3 trên chính đầu ra đó
  → scorer → H1 / H2′-a / H4′ → results-d1.md
```
