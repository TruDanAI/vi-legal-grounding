# P-D1 — Bản sửa đổi 03: chốt cỡ mẫu, ngân sách, contract scorer

**Soạn:** 23/08/2026 · **Chưa trial nào chạy.** · **Commit TRƯỚC trial đầu tiên.**
**Sửa:** `PROTOCOL-AMENDMENT-02.md` (`3aab38e`) mục 3, và `PROTOCOL.md §7`.

Số in ra từ `python amendment_stats.py`.

---

## 1. Hai lỗi trong Amendment 02 mục 3

| lỗi | đúng là |
|---|---|
| *"900×1 + 100×3 = cùng chi phí sinh"* | Subset lặp **nằm trong** 900 nên vẫn phát sinh lượt sinh thêm. Tổng là **1.098**, không phải 900 |
| *"power gấp 3"* | **Cỡ mẫu hiệu dụng** gấp ~3. Power tăng **phi tuyến** và chặn trên bởi 1 |

---

## 2. Thiết kế chốt

| | |
|---|---|
| Trial khẳng định chính | **900 `qid` duy nhất = 300/tầng** |
| Subset đo tính lặp lại | **99 `qid` = 33/tầng**, phân tầng, chạy thêm **2 lượt** |
| Tổng lượt sinh trước khi sửa | **1.098** |

**Luật cắt giảm khi thiếu ngân sách:** giảm **subset lặp** trước. **Không** được giảm
900 `qid` chính. Lý do: H1 cần **câu hỏi độc lập**, không cần sinh lặp; subset lặp chỉ
phục vụ mô tả độ ổn định.

**MDE (power 80%, α=.05) theo cỡ mẫu:**

| n/tầng | nền 5% | nền 10% | nền 20% |
|---|---|---|---|
| 100 *(cũ)* | 12,4 | 15,0 | 17,9 pp |
| **300** *(chốt)* | **6,2** | **7,9** | **9,9 pp** |
| 1.300 *(trần kho)* | 2,7 | 3,5 | 4,6 pp |

---

## 3. Ngân sách

Ngữ cảnh mỗi lượt = `300 (system) + 83 (câu hỏi) + 5 × 554 (passage) = 3.153` token vào.
`gemini-2.5-flash-lite`, $0,10 / $0,40 trên 1M.

| khoản | lượt (WDA 20%) | tổng |
|---|---|---|
| sinh câu trả lời | 1.098 | $0,522 |
| sửa sau khi bị chặn | 220 | $0,116 |
| judge C1 (chung), 3 lần | 3.294 | $1,368 |
| judge C2 (có mục tiêu), WDA + chứng ghép cặp, 3 lần | 1.320 | $0,256 |
| **TỔNG** | | **$2,26** |

Ở WDA 10% → $2,08. Ở 30% → $2,45. **Trần $12 giữ nguyên**, cưỡng chế bằng
`--max-cost-usd` chứ không bằng lời hứa.

**Đo được** (từ kho): `TOK_PASSAGE=554`, `TOK_QUESTION=83`, 2,01 ký tự/token.
**Giả định, phải kiểm bằng lô thử 20 câu trước khi chạy thật:** `TOK_SYSTEM=300`,
`TOK_ANSWER=400`, `TOK_JUDGE_OUT=150`.

### Ràng buộc thật không phải tiền, mà là kho

Ở $12 có thể chạy tới ~1.300/tầng — nhưng `near` chỉ còn **~1.312 ứng viên** sau khi lọc
CHL, nên đó cũng là trần vật lý. Ghi lại để không ai tưởng 300/tầng là do hết tiền:
**300/tầng là lựa chọn, không phải giới hạn.** Nâng lên 500/tầng (MDE 5,9 pp ở nền 10%)
tốn thêm ~$0,4. Quyết định vẫn thuộc tác giả; Amendment này không tự đổi.

---

## 4. Contract scorer — khoá định danh

Scorer **không** được giả định số lượt chạy cố định. Mỗi bản ghi mang đủ:

| khoá | ý nghĩa |
|---|---|
| `qid` | **đơn vị phân tích**. Bootstrap resample theo khoá này |
| `generation_run_id` | lượt sinh thứ mấy của `qid` đó (`1` với 801 câu, `1..3` với 99 câu subset) |
| `generation_role` | `main` \| `reproducibility` |
| `judge_type` | `none` \| `c1_generic` \| `c2_targeted` |
| `judge_run_id` | lượt chấm thứ mấy — judge không tất định, phải tách khỏi lượt sinh |
| `repair_attempt` | `0` = bản gốc, `1` = sau một lượt sửa |

Nhờ vậy số lượt chạy là **biến**, không phải hằng số nhúng trong schema — và câu hỏi
"1 lượt hay 3 lượt" không còn chặn việc viết scorer.

Nhắc lại từ Amendment 02: `WDA ⇒ G3` (không phải `⇔`), nên scorer phải ghi **cả hai**
nhãn tách biệt, và báo cáo phân rã `G3 violations = WDA ∪ other-wrong-document`.

---

## 5. Việc tiếp theo

```
Amendment 03 (file này)
  → synthetic fixtures        ← ca biên viết tay, không cần LLM
  → scorer                    ← offline, $0
  → lô thử 20 câu             ← kiểm 3 giả định token ở mục 3
  → retrieval (R0 / R1 retrieval-only)
  → generator → gate → trial thật
```
