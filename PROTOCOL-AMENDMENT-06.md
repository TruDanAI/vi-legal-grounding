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
| judge C2 (có mục tiêu), 3 lần | 3 291 | 0,000083 | **$0,2745** | $0,256 |
| **TỔNG** | | | **$1,5854** | **$2,262** |

**Trần $12 giữ nguyên** và không bị đụng tới: chiếu mới dùng **13,2%** trần.

Ghi chú về từng con số:

* **1 097 lượt sinh** = 899 (lô chính, sau Amendment 05) + 99×2 (subset lặp). Amendment
  03 ghi 1 098 khi lô chính còn 900 câu. Subset 99 `qid` được **đóng băng trước lượt gọi
  API đầu tiên** ở `data/repeat_subset.json` (`build_repeat_subset.py`, seed 20260824,
  33/tầng, sha256 `f742cc12d9ae4664`) — chọn sau khi thấy kết quả lô chính là chọn theo
  kết quả.
* **165 lượt sửa** suy từ tỷ lệ vi phạm cổng **15%** quan sát ở lô thử (3/20). Đây là
  con số **của 20 câu held-out**, không phải ước lượng cho lô chính — tỷ lệ thật chỉ
  biết sau khi lô chính chạy. Amendment 03 giả định 20%.
* **3 291 lượt C2** — xem mục 3.1: phạm vi C2 được chốt là **toàn bộ** đầu ra Arm A,
  không phải "WDA + chứng ghép cặp". Amendment 03 costed 1 320 lượt cho phương án thu
  hẹp; chênh lệch là **+$0,164**.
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

### 3.1 Phạm vi chấm của C2 — giải quyết một mâu thuẫn giữa các bản sửa đổi

Ba bản sửa đổi nói ba điều khác nhau, và ghép lại thì **không tính được** thứ mà H4′
đòi. Trình tự đúng:

| | nói gì |
|---|---|
| **A01 C4** | C2 = judge có mục tiêu, chạy trên đầu ra Arm A |
| **A02 §7** | *"**Nếu vượt ngân sách**: chạy C2 trên toàn bộ ca `WDA` + nhóm chứng sạch ghép cặp, thay vì cả 900 lượt"* |
| **A03 §3** | bảng ngân sách costed phương án thu hẹp: 1 320 lượt |
| **A04 §3** | H4′ **sửa lần cuối**: mẫu số là **toàn bộ `g3_violation`**, `WDA` chỉ là lát cắt |

**Mâu thuẫn là có thật.** Từ A02 mục 1: `WDA ⇒ g3_violation` nhưng **không** ngược lại —
`g3_violation` còn chứa nhánh `OTHER_WD` (sai văn bản, **sai luôn** tiêu đề). Nếu C2 chỉ
chấm `WDA` + chứng ghép cặp thì **toàn bộ nhánh `OTHER_WD` không được chấm**, và
`C2 recall trên g3_violation` mà A04 đòi là **không tính được**.

**Hai lý do độc lập cùng chỉ về một kết luận:**

1. **Điều kiện kích hoạt của A02 chưa bao giờ đúng.** Việc thu hẹp có điều kiện —
   *"nếu vượt ngân sách"*. Ngay tại A03, tổng ước tính là **$2,26 trên trần $12**; đo
   thật ở bản sửa đổi này là **$1,59**. Ngân sách **chưa từng** bị vượt, nên nhánh thu
   hẹp **chưa từng** được kích hoạt. A03 đã costed nhánh dự phòng **trước khi** điều
   kiện của nó xảy ra.
2. **Chọn "WDA + chứng ghép cặp" là chọn theo kết quả.** Muốn biết ca nào là `WDA` thì
   phải chấm điểm lô chính trước — tức là chọn tập đánh giá **sau khi nhìn kết quả**.
   Chấm toàn bộ thì không phải chọn gì cả.

> **Chốt: C2 chấm TOÀN BỘ 1 097 đầu ra ban đầu của Arm A, × 3 lượt = 3 291 lượt.**

Nó bao phủ trọn `g3_violation` (cả `WDA` lẫn `OTHER_WD`), có sẵn nhóm chứng sạch là
phần còn lại, không cần ghép cặp, không chọn tập sau khi thấy kết quả. Giá phải trả:
**+$0,164**.

**Bản sửa đổi nào đè bản nào:** A04 §3 đè A01 C4 về **mẫu số** của H4′ (nó tự ghi "sửa
lần cuối"). A02 §7 vẫn còn hiệu lực nhưng **điều kiện của nó không xảy ra**. A03 chỉ là
bảng chi phí, không phải quyết định phạm vi — con số 1 320 của nó được thay bằng 3 291
ở mục 2, và con số đăng ký trước vẫn để nguyên trong cột bên cạnh.

### 3.2 Độ lệch giữa các lượt — quan sát vận hành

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
