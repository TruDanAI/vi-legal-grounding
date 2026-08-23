# P-D1 — Bản sửa đổi 04: phụ thuộc cụm, tương phản chính, và bốn quyết định

**Soạn:** 23/08/2026 · **Chưa trial nào chạy.** · **Commit TRƯỚC khi đóng băng 900 `qid`.**
**Sửa:** `PROTOCOL-AMENDMENT-03.md` (`79d47d7`) mục 2 và 4.

Số in ra từ `python amendment_stats.py`.

---

## 1. Phụ thuộc cụm: MDE ở Amendment 03 **lạc quan**

Amendment 03 ghi `MDE = 7,9 pp` ở `n=300/tầng`. Con số đó coi 300 `qid` là **300 quan
sát độc lập**. Không phải.

Tầng `exact` lấy mẫu theo **passage**, nên nhiều `qid` dùng chung tiêu đề, và — nghiêm
trọng hơn — dùng chung **văn bản**:

| cách lấy mẫu | 300 qid rơi vào | max qid/văn bản |
|---|---|---|
| theo passage *(hiện tại)* | 190 tiêu đề, **99 văn bản** | **36** |
| 1 qid / tiêu đề | 300 tiêu đề, **64 văn bản** | **55** ← *tệ hơn* |

**Lấy 1 qid mỗi tiêu đề chữa được cụm tiêu đề nhưng làm cụm văn bản tệ đi** — vì các
tiêu đề va chạm tập trung ở một số ít văn bản lớn.

**Trần cứng:** chỉ **151 văn bản** có passage CHL mang tiêu đề va chạm (`exact`), và
**147 văn bản** cho pool `near`/`none`. Không cách lấy mẫu nào cho quá ~151 cụm độc lập
ở mức văn bản.

MDE hiệu chỉnh theo *design effect* `DE = 1 + (m−1)·ICC`, nền 10%:

| n danh nghĩa | cụm (văn bản) | ICC 0,1 | ICC 0,3 | ICC 0,5 |
|---|---|---|---|---|
| 300 | 133 *(k=3)* | 8,5 pp | **9,5 pp** | 10,5 pp |
| 300 | 99 *(không trần, hiện tại)* | 8,8 pp | **10,4 pp** | 11,8 pp |
| 300 | 64 | 9,5 pp | 12,1 pp | 14,5 pp |

> **Sửa:** ghi nhận `MDE = 7,9 pp` chỉ đúng khi `ICC ≈ 0`. Con số thiết kế phải báo
> **theo dải ICC**, và `ICC` phải được **đo từ dữ liệu thật** rồi báo cáo, không giả định.

### Cách lấy mẫu chốt cho `exact`

Trần **3 `qid` mỗi văn bản**, ưu tiên trải đều tiêu đề trước:

| trần k | lấy được | văn bản | tiêu đề | m | MDE @ICC 0,3 |
|---|---|---|---|---|---|
| 2 | 280 | **151** *(trần cứng)* | 177 | 1,85 | 9,4 pp |
| **3** ✅ | **300** | **133** | **221** | 2,26 | **9,5 pp** |
| 5 | 300 | 105 | 296 | 2,86 | 10,2 pp |
| không trần | 300 | 77 | 300 | 3,90 | 11,3 pp |

`k=3` là điểm duy nhất đạt đủ 300 mà vẫn giữ được 133 cụm. `k=2` chạm đúng trần cứng
nhưng chỉ được 280.

### Suy diễn phải theo cụm

Cụm còn lại **không** được bỏ qua mà phải đưa vào phép suy diễn:

> **Bootstrap resample theo `gold_doc` trước, rồi `qid` bên trong văn bản, rồi lượt chạy
> bên trong `qid`.** Ba tầng. Chuyển từ `ai-code-auditor/benchmark/analyze_runs.py`,
> vốn đã có bootstrap phân tầng + delta theo cặp — chỉ thêm một tầng cụm.

`near`/`none` cũng bị cụm nhẹ hơn (100 qid → 62 và 51 văn bản), nên áp dụng cùng luật.

---

## 2. Tương phản chính của H1 = `exact − none`

MDE ở trên chỉ tính cho **so hai nhóm**. So ba nhóm cần hiệu chỉnh đa so sánh và làm
mọi ngưỡng rộng thêm.

| | |
|---|---|
| **H1 khẳng định** | `WDA(exact) − WDA(none)` — **một** tương phản hai nhóm |
| thứ cấp | `near`, và liều–đáp ứng theo `collision_count` |

Kết quả thứ cấp báo cáo kèm KTC nhưng **không** dùng để tuyên bố khẳng định.

---

## 3. C2 chấm trên `g3_violation`, không phải `WDA`

Từ Amendment 02: `WDA ⇒ G3` nhưng không ngược lại. Oracle mà C2 phải bị đem ra so là
**toàn bộ `g3_violation`**, vì đó mới là thứ cổng tất định thực sự bắt.

> **H4′ (sửa lần cuối):** trên cùng tập output Arm A, LLM-judge bỏ sót bao nhiêu % số ca
> **`g3_violation`** mà oracle bắt được?
>
> `WDA` là **tập con** — báo cáo recall trên `WDA` **riêng**, như một lát cắt, không phải
> mẫu số chính.

---

## 4. Lô thử 20 câu = **thử chi phí/token**, không phải thử chất lượng

| được làm | **cấm** |
|---|---|
| đo token vào/ra thật | xem nội dung câu trả lời để chỉnh prompt |
| kiểm 3 giả định `TOK_SYSTEM` / `TOK_ANSWER` / `TOK_JUDGE_OUT` | chọn ví dụ, sửa retrieval theo kết quả |

20 câu này lấy **held-out**, **không** nằm trong 900 `qid` chính. Nhìn chất lượng rồi
chỉnh là tinh chỉnh trên tập đánh giá — hỏng tính khẳng định của thí nghiệm.

**`cl100k_base` (554 token/passage) chỉ là proxy.** Số thật lấy từ **`usage_metadata`
của Gemini** trong chính lô thử, rồi cập nhật lại bảng ngân sách ở Amendment 03.

---

## 5. Bổ sung contract scorer (nối tiếp Amendment 03 mục 4)

| khoá thêm | ý nghĩa |
|---|---|
| `gold_doc` | **khoá cụm ngoài cùng** cho bootstrap ba tầng |
| `heading` | khoá cụm phụ, để đo `ICC` theo tiêu đề riêng |
| `collision_count` | phân tích liều–đáp ứng thứ cấp |
| `g3_violation` | nhãn oracle — **mẫu số chính của H4′** |
| `wda` | tập con của `g3_violation`, báo cáo riêng |

---

## 6. Thứ tự còn lại

```
Amendment 04 (file này)
  → synthetic fixtures + scorer          ← offline, $0   ← LÀM NGAY
  → sync build_corpus.py:
       300/tầng · exact buộc CHL · trần 3 qid/văn bản
       lưu collision_count + bằng chứng near
  → đóng băng questions
  → lô thử 20 câu held-out (chỉ đo token)
  → retrieval R0 / R1-retrieval-only
  → generator → gate → trial thật
```
