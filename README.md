# vi-legal-grounding

> Đo **deceptive grounding** — câu trả lời dẫn nguồn **có thật**, nội dung **đúng**,
> nhưng **thuộc về văn bản khác** — trên hỏi–đáp văn bản pháp luật Việt Nam, rồi chặn
> nó bằng một cổng kiểm **tất định, không gọi LLM**.

Thí nghiệm được **đăng ký trước**. Giả thuyết, ngưỡng bác bỏ và cách sinh dữ liệu nằm
trong [`protocol/PROTOCOL.md`](protocol/PROTOCOL.md), commit vào git **trước trial đầu tiên**.

---

## 1. Vấn đề, nói bằng tiếng người

Bạn hỏi một trợ lý AI về luật. Nó trả lời trôi chảy, **có trích dẫn**, trích dẫn ấy
**trỏ vào một điều luật có thật**, và nội dung điều luật ấy **đúng là nói về chuyện
bạn hỏi**.

Chỉ có điều: đó là điều luật của **một luật khác**.

Mọi phép kiểm tự động hiện nay **chấm câu trả lời đó là đạt** — không bịa, trích dẫn
thật, nội dung khớp. Kiểu hỏng này vừa được đặt tên tháng 7/2026:
[*Deceptive Grounding*](https://arxiv.org/abs/2607.09349).

**Vì sao luật Việt Nam là môi trường sinh lỗi này một cách tự nhiên** — đã đo trên
chính kho ngữ liệu của dự án:

| Tiêu đề Điều | Xuất hiện ở |
|---|---|
| `"giải thích từ ngữ"` | **198 văn bản** |
| `"phạm vi điều chỉnh"` | **163 văn bản** |
| `"các hành vi bị nghiêm cấm"` | **64 văn bản** |

Tổng cộng **1,022 tiêu đề Điều** xuất hiện ở từ 2 văn bản trở lên trên toàn corpus.
Tính riêng kho được phép làm đáp án vàng — tức đã loại 280 khoá `(số hiệu, Điều)`
trùng — còn **987 tiêu đề, phủ 3,457 Điều**; đó chính là tầng `exact` ở mục 2 của
[`protocol/PROTOCOL.md`](protocol/PROTOCOL.md). Không cần cấy lỗi — bẫy có sẵn.

> Mọi con số trong mục này in ra từ [`stats.py`](stats.py) (`python stats.py`), kèm
> định nghĩa từng con số. Không trích số nào không có trong output của nó.
>
> `data/` **không nằm trong git** (38MB). Dựng lại trước khi chạy `stats.py`:
> `python build_corpus.py` — nguồn ghim ở revision `decbf8d7`, không gọi LLM, không
> nhãn tay, tất định theo seed `20260822`, nên ra đúng cùng bộ số.

### Vì sao vẫn cần cổng kể cả khi model giỏi

Cổng làm **hai** việc, người ta hay chỉ thấy một:

| | Khi model tốt lên |
|---|---|
| **Sửa** — chặn câu trả lời sai | giá trị **giảm** |
| **Biết** — chứng minh tỉ lệ là bao nhiêu | giá trị **không giảm** |

Máy báo khói không mất giá trị khi nhà không cháy. Và **Luật số 134/2025/QH15**
(hiệu lực 01/03/2026) buộc hệ AI rủi ro cao phải **đánh giá sự phù hợp** — ở đó,
*"model của tôi tốt"* không phải bằng chứng; **một con số đo được kèm phương pháp lặp
lại được** mới là.

---

## 2. Trạng thái

**Hai thí nghiệm đã chạy xong.** Số đo nằm ở [`RESULTS-D1.md`](RESULTS-D1.md) và
[`RESULTS-D2.md`](RESULTS-D2.md) — đó là nguồn sự thật, không phải mục này.

| | |
|---|---|
| Protocol đăng ký trước + 6 sửa đổi | ✅ commit **trước trial đầu tiên** |
| Ngữ liệu dựng & kiểm | ✅ 18,688 Điều / 305 văn bản |
| Bộ câu hỏi Tầng 1 | ✅ **899 câu** — 301 `exact` / 299 `near` / 299 `none` |
| Bộ câu hỏi Tầng 2 | ✅ 30 câu thật — ⬜ **chưa soát tay, chưa được dùng để kết luận** |
| Truy hồi (BM25 + embedding) | ✅ `word+weighted_a70`, R@5 = **0,922** |
| Sinh + cổng G1–G4 | ✅ tất định, **không gọi LLM** |
| Scorer, judge, validator | ✅ có unit test, chạy offline |
| **P-D1** — deceptive grounding | ✅ đã chạy → [`RESULTS-D1.md`](RESULTS-D1.md) |
| **P-D2** — prompt cho phép từ chối | ✅ đã chạy → [`RESULTS-D2.md`](RESULTS-D2.md) |
| Chi phí đã tiêu | **$2,99** (D1 $2,38 · D2 $0,60) |

**Ba kết quả, nói ngắn:**

1. **H3 bị bác bỏ.** Cả 2/2 ca sai văn bản đều xảy ra khi truy hồi **đã trượt** — trên
   ngữ liệu này, deceptive grounding là hệ quả của lỗi truy hồi, không phải hiện tượng
   độc lập. `WDA` = 2/899; KTC chứa 0 nên **không tuyên bố** H1.
2. **Cho model quyền từ chối không đổi gì.** 0/899 lần dùng, kể cả trên 70 câu mà đáp án
   vàng không hề có trong ngữ cảnh. Đây là phản biện mạnh nhất chống lại kết quả D1, và
   nó đã được kiểm và loại.
3. **Kênh văn xuôi và kênh trích dẫn không đồng ý với nhau.** Model viết *"không đủ căn
   cứ"* trong `answer` rồi đồng thời phát ra một trích dẫn tự tin ở `primary_evidence`.
   Hệ phía sau đọc field, không đọc văn xuôi.

## 3. Bản đồ repo

| | |
|---|---|
| **`protocol/`** | Giả thuyết, ngưỡng, luật phân tích — **commit trước trial đầu tiên**. `PROTOCOL.md` (P-D1) + 6 sửa đổi · `PROTOCOL-D2.md` + 4 sửa đổi · `RETRIEVAL-CONTRACT.md` |
| **`RESULTS-D1.md`** · **`RESULTS-D2.md`** | Số đo. **Đây là nguồn sự thật**, không phải README. |
| dựng dữ liệu | `build_corpus.py` → `patch_article_ids.py` → `build_splits.py` → `build_tier2.py` → `build_repeat_subset.py` |
| chạy thí nghiệm | `retrieval.py` → `generate.py` → `judge.py` |
| chấm & kiểm toàn vẹn | `scoring.py` · `analyze_h4.py` · `analyse_d2.py` · `validate_run.py` |
| cổng trích dẫn | `rescore_g2_lenient.py` (bộ nới) · `gate_g2_prime.py` (G2′, phân rã theo khoản) |
| tiện ích | `stats.py` · `amendment_stats.py` · `resummarise.py` |
| **`tests/`** | 177 test, chạy offline, **$0** — `python -m unittest discover -s tests -t .` |

`data/` và `runs/main`, `runs/d2` là **hiện vật**, không phải mã nguồn. `data/` không vào
git (38 MB) — dựng lại bằng `python build_corpus.py`.

**Kiểm thứ tự commit của protocol** — git chứng minh, không phải lời khai:

```bash
git log --follow --format='%h %ad %s' --date=iso -- protocol/PROTOCOL.md
git log --follow --format='%h %ad %s' --date=iso -- protocol/PROTOCOL-D2.md
```

`--follow` là bắt buộc: hai file này được dời vào `protocol/` ngày 27/08/2026, **sau khi
cả hai thí nghiệm đã chạy xong**. Ngày commit gốc không đổi.

---

## 4. Ngữ liệu

Nguồn: [`undertheseanlp/UTS_VLC`](https://huggingface.co/datasets/undertheseanlp/UTS_VLC),
**giấy phép MIT**, ghim revision `decbf8d7c0e1f18bdf1d4dcb429ff0fc322d4231`,
split `2026` — ảnh chụp hiệu lực đã đối chiếu với **vbpl.vn** (CSDL quốc gia về pháp
luật, Bộ Tư pháp). Metadata hiệu lực lấy từ `database/vn_law.sqlite` cùng repo.

| | |
|---|---|
| Văn bản trong nguồn | **306** — Hiến pháp, Bộ luật, Luật |
| Văn bản còn passage sau lọc | **305** |
| Passage cấp Điều (sau lọc) | **18,688** |
| Trong đó `CHL` còn hiệu lực | 7,426 |
| `HHL1P` hết hiệu lực một phần | 11,163 |
| Khoá `(số hiệu, Điều)` **trùng** → loại khỏi đáp án vàng | **280** (565 dòng) |
| Passage dùng làm đáp án được | **18,123** |

Bộ lọc: tiêu đề Điều ≥ 8 ký tự, thân Điều ≥ 200 ký tự.

> **Khoá trùng là một tính chất thật của dữ liệu**, không phải bug — một số văn bản
> lặp lại số Điều (phụ lục, hoặc luật sửa đổi trích nguyên văn Điều của luật khác).
> `--selfcheck` bắt được điều này ngay lần chạy đầu, **trước khi tiêu một xu nào**.

`data/` **không vào git** — dựng lại từ script, không chép qua repo.

---

## 5. Bộ câu hỏi

### Tầng 1 — 899 câu, sinh máy, đáp án tất định

Tiêu đề Điều → câu hỏi. `(số hiệu, Điều)` → đáp án vàng. **Không nhãn tay, không gọi
LLM, không có bước nào để rò rỉ đáp án.**

> *"Trong Luật Đấu giá tài sản (số 01/2016/QH14), quy định về **"Đấu giá không
> thành"** nằm ở Điều nào và nội dung ra sao?"* → vàng = `01/2016/QH14`, Điều 52.

Ba tầng độ khó, **lấy từ dữ liệu chứ không cấy**:

| Tầng | Định nghĩa | Ứng viên | Lấy |
|---|---|---|---|
| `exact` | tiêu đề Điều **y hệt** ở ≥2 văn bản khác nhau | 3,457 | **301** |
| `near` | tiêu đề duy nhất, có tiêu đề **Jaccard ≥ 0.60** ở văn bản khác | 1,312 | **299** |
| `none` | tiêu đề duy nhất, không hàng xóm gần — **nhóm đối chứng** | 4,506 | **299** |

Seed `20260822`, chốt trước trial đầu tiên. `near`/`none` chỉ lấy văn bản `CHL`.

> Cỡ mẫu 100/tầng là thiết kế gốc; **Amendment 03** nâng lên ~300/tầng và **Amendment 05**
> chốt ở **301/299/299 = 899**. Cột *Ứng viên* của `near`/`none` là pool trước Amendment 05
> và chưa tính lại; `exact` = 3,457 là số hiện hành của `stats.py`.

### Tầng 2 — 30 câu thật, và ranh giới của phương pháp

Người dùng thật không nêu số hiệu văn bản:

> *"Tôi cho người quen vay tiền thì được phép lấy lãi tối đa bao nhiêu?"*
> → vàng = `91/2015/QH13` Điều 468 (*Lãi suất* — "không vượt quá 20%/năm")

**Hệ quả không né được: G3 không áp dụng được cho Tầng 2.** G3 so số hiệu được dẫn
với số hiệu **nêu trong câu hỏi**; câu hỏi không nêu gì thì không có gì để so.

**Đó là phát hiện, không phải lỗi:**

> Kiểm quy kết thực thể **chỉ tất định được khi thực thể đã được nêu rõ**. Hỏi tự
> nhiên → thực thể phải được **suy ra** → bước suy ra đó **không tất định được**.

Nên phân rã đúng cho hệ thật là **hai bước, đo riêng**:

| Bước | Bản chất | Đo bằng |
|---|---|---|
| 1. Giải thực thể — *câu này về văn bản nào?* | **xác suất** | độ chính xác chọn văn bản |
| 2. Kiểm quy kết — *có dẫn đúng văn bản đó không?* | **tất định** | G3 |

| Tầng 2 | |
|---|---|
| Số câu | **30**, 9 miền (hôn nhân, dân sự, thừa kế, đất đai, tiêu dùng, giao thông, giáo dục, hợp tác xã, y tế) |
| Trạng thái hiệu lực | **30/30 `CHL`** |
| Câu có văn bản khác cũng hợp lý | **7/30**, đánh dấu `ambiguous`, báo cáo riêng |
| Cổng áp dụng được | **G1, G2, G4** — không G3 |

> ⚠️ **Khai báo bắt buộc ghi trong luận văn:** bộ 30 câu **do trợ lý AI soạn**, đối
> chiếu máy với kho đóng băng. **Đáp án vàng không do AI phán xử** — nó là khoá có
> thật. `build_tier2.py --review` in nguyên văn Điều vàng để soát tay (~30 phút).
> **Chưa soát thì Tầng 2 chưa được dùng để kết luận.**

---

## 6. Hệ được đo

```
câu hỏi
  │
  ├─► truy hồi lai (BM25 + embedding) trên TOÀN BỘ 18,688 passage, top-k = 5
  │      ↑ KHÔNG lọc trước theo số hiệu — hệ thật cũng đánh chỉ mục toàn kho
  │
  ├─► LLM sinh câu trả lời, bắt buộc kèm trích dẫn (số hiệu, Điều)
  │
  └─► [Arm B] CỔNG TẤT ĐỊNH  ──►  đạt / bị chặn + lý do
```

### Cổng — 4 phép kiểm, **không gọi LLM lần nào**

| | Kiểm gì | Bắt lỗi gì | Nguồn gốc |
|---|---|---|---|
| **G1** | `(số hiệu, Điều)` được dẫn có trong kho không | bịa trích dẫn | `validate_report` |
| **G2** | đoạn trích có khớp **nguyên văn** thân Điều không | dẫn đúng địa chỉ, sai nội dung | `validate_report` |
| **G3** | số hiệu được dẫn == số hiệu **nêu trong câu hỏi** | **deceptive grounding** | ⭐ **mới** |
| **G4** | `status_code` của văn bản được dẫn | dẫn văn bản hết hiệu lực | ⭐ mới, **không nằm trong giả thuyết nào** |

Vi phạm → từ chối, trả lý do, cho model **một** lần sửa. Lần hai vẫn vi phạm → ghi
là *blocked*.

### Ba arm

| Arm | Cách kiểm | Manifest |
|---|---|---|
| **A** | không kiểm gì | `gate: none` |
| **B** | cổng tất định G1–G4 | `gate: deterministic` |
| **C** | **LLM-as-judge** kiểu RAGAS/DeepEval | `gate: llm_judge` |

A và B chỉ khác **một biến môi trường**; hash mã nguồn giống hệt. **Arm C chấm lại
chính đầu ra của Arm A**, không sinh lại — nên so sánh là trên cùng một tập.

---

## 7. Chỉ số

| Ký hiệu | Nghĩa |
|---|---|
| **DG** | dẫn số hiệu **≠** vàng, **nhưng** tiêu đề Điều được dẫn **khớp** vàng → *đúng nội dung, sai văn bản* |
| **FAB** | `(số hiệu, Điều)` được dẫn **không tồn tại** |
| **WA** | đúng số hiệu, **sai** số Điều |
| **CIT** | trích dẫn đúng **cả hai** |
| **R@5** | passage vàng có nằm trong top-5 truy hồi không |
| **FB** | **chặn nhầm** — trích dẫn đúng nhưng bị cổng từ chối |

**R@5 tách nguyên nhân** — phân biệt *lỗi truy hồi* với *lỗi quy kết*.
**FB đo cái giá của cổng** — nêu lợi mà giấu hại là gian lận trong báo cáo đánh giá.

---

## 8. Giả thuyết đăng ký trước

| | Phát biểu | Bác bỏ nếu |
|---|---|---|
| **H1** | `DG(exact) > DG(near) > DG(none)` | `DG(exact) − DG(none) < 2 × nhiễu` |
| **H2** | `DG(Arm B) < DG(Arm A)` ở cả ba tầng | `DG(A) − DG(B) < 2 × nhiễu` |
| **H3** ⚠️ | có ca DG **dù truy hồi thành công** | ≥95% ca DG là ca `R@5 = 0` |
| **H4** ⭐ | `bắt DG(Arm B) > bắt DG(Arm C)` | `bắt(B) − bắt(C) < 2 × nhiễu` |
| **E1** | `R@5(tách từ) > R@5(âm tiết)` | chênh lệch `< 2 × nhiễu` |

**H3 có thể giết tiền đề của cả dự án, và được đăng ký trước một cách cố ý.** Nếu bị
bác, kết luận đúng là *"trên ngữ liệu này, DG chỉ là lỗi truy hồi đội lốt"* — phải
báo cáo đúng thế.

**H4 độc lập với H3** → kết quả chính không đổ theo nếu tiền đề đổ.

### E2 — mở rộng có điều kiện: *"model mạnh hơn có tự hết lỗi này không?"*

> **Nếu** `DG(exact, flash-lite) > 2 × nhiễu` → chạy lại đúng 300 câu đó trên
> `gemini-2.5-flash` và `gemini-2.5-pro`, chỉ đổi `$env:AUDITOR_MODEL`.

| DG theo bậc model | Kết luận phải viết |
|---|---|
| về ~0 ở `pro` | vấn đề **năng lực** — cổng còn giá trị *biết*, mất giá trị *sửa*. Nói thẳng |
| giảm nhưng còn | cổng có giá trị ở đúng bậc model doanh nghiệp trả nổi + bảng `$/lần` |
| không giảm / tăng | vấn đề **cơ chế** — trùng phát hiện model fine-tune có DG tới **86.7%** |

Điều kiện không đạt → **E2 không chạy**, và không đi tìm ngữ liệu khác cho tới khi ra
số đẹp.

---

## 9. Luật nhiễu — sửa đúng lỗ hổng của X6

Ở thí nghiệm X6 (dự án trước), ngưỡng đăng ký trước là **≥10 điểm**, rồi sàn nhiễu đo
ra **10.7** — ngưỡng đó vô nghĩa ngay từ lúc viết ra. Lần này:

1. Chạy **Arm A ba lần**, cùng seed, cùng câu hỏi.
2. **Nhiễu** := `max(DG) − min(DG)` qua ba lần, tính **riêng từng tầng**.
3. Mọi ngưỡng = **2 × nhiễu đo được**.

> **Luật được cố định trước; con số điền sau.** Ngưỡng vì thế không thể vô tình nằm
> dưới sàn nhiễu.

Nhiễu phải ghi vào `results-d1.md` **trước** khi phán quyết bất kỳ giả thuyết nào.

---

## 10. Ngân sách

| | |
|---|---|
| Sinh câu trả lời | 300 × 3 = **900** lượt |
| Chấm bằng judge (Arm C) | 300 × 3 = **900** lượt |
| Sửa sau khi bị chặn (Arm B) | tối đa 1 lượt / ca vi phạm |
| Model | `gemini-2.5-flash-lite` qua `$env:AUDITOR_MODEL` |
| Truy hồi + E1 | **$0** — chạy cục bộ trên RTX 3050 Ti 4GB |
| **Trần chi thí nghiệm chính** | **$12** — vượt thì dừng, ghi lại, không âm thầm chạy tiếp |
| E2 | trần riêng, quyết định khi kích hoạt |

---

## 11. Giới hạn đã biết — ghi trước, không phải bào chữa sau

1. **G4 không nằm trong giả thuyết nào.** Split `2026` là ảnh chụp *đang hiệu lực*:
   **không có văn bản `HHL` hết hiệu lực toàn bộ**, chỉ 8 họ văn bản có cả bản sống
   lẫn bản chết. Đo trên nền đó rồi tuyên bố về "bẫy thời gian" là bịa số.
2. **Chỉ có Luật / Bộ luật / Hiến pháp.** Không có **Nghị định, Thông tư** — đúng
   những tầng doanh nghiệp nhỏ hay nhầm nhất. Câu kiểu *"ưu đãi thuế cho hộ kinh
   doanh"* **không trả lời đúng được** từ kho này.
3. **Câu hỏi Tầng 1 là câu tra cứu, không phải câu suy luận.** Không có câu bắc cầu
   nhiều văn bản.
4. **Tầng 1 nêu thẳng số hiệu** — điều kiện **dễ nhất có thể**. DG xảy ra trong điều
   kiện này là bằng chứng mạnh hơn nhiều.
5. **Ảnh chụp hiệu lực chốt 29/05/2026** (`vbpl_checked_at`); thí nghiệm chạy 8/2026.
6. **Bài toán dễ hơn bài gốc.** Số hiệu văn bản là định danh chuẩn; tên thuốc có đồng
   nghĩa và tên thương mại. **Đây là phát hiện, không phải điểm yếu giấu đi:** cái khó
   của entity-attribution verification nằm ở **bước giải thực thể**, không ở bước kiểm.
7. **Tách từ `underthesea` không hoàn hảo** — `"an ninh mạng"` bị tách thành
   `an ninh` + `mạng`.
8. **Kho đóng băng, không tra web trực tiếp.** Đó là điều kiện để tái lập được; tra
   nguồn trực tiếp là **kiến trúc triển khai**, không phải kiến trúc thí nghiệm.

---

## 12. Kế hoạch — thứ tự không được đảo

| # | Việc | Ai làm | Trạng thái |
|---|---|---|---|
| 0 | **3 tiếng viết lại `validate_report` + `build_clean_consensus`** ở `ai-code-auditor` | **bạn** | ⬜ **cửa ải** |
| 1 | Xin rubric khoa / gặp thầy hướng dẫn | bạn | ⬜ |
| 2 | Soát tay 30 câu Tầng 2 (`--review`, ~30 phút) | bạn | ⬜ |
| 3 | Viết truy hồi BM25 + embedding | | ⬜ |
| 4 | Viết sinh câu trả lời + cổng G1–G4 | | ⬜ |
| 5 | Viết scorer + `test_*.py` | | ⬜ |
| 6 | **Đo sàn nhiễu** (Arm A × 3) → ghi vào results | | ⬜ |
| 7 | Chạy Arm B, Arm C | | ⬜ |
| 8 | E1 — tách từ ($0) | | ⬜ |
| 9 | E2 — nếu điều kiện kích hoạt đạt | | ⬜ |
| 10 | `results-d1.md` — nhiễu trước, phán quyết sau | | ⬜ |
| 11 | Trình xem kết quả: **một file HTML tự chứa, chỉ đọc** | | ⬜ |
| 12 | Viết luận văn tiếng Anh | bạn | ⬜ |

**Bước 0 không đảo được.** Bước 6 phải xong trước bước 10 — nhiễu ghi trước, phán
quyết sau.

**Về bước 11:** trình xem **chỉ đọc**, không phải bảng điều khiển. Một giao diện cho
phép chỉnh rồi chạy lại là lời mời gọi *"đổi model xem số có đẹp hơn không"* — và làm
hỏng toàn bộ giá trị của việc đăng ký trước.

---

## 13. Lệnh

```powershell
E:\venvs\ai-code-auditor\Scripts\Activate.ps1

python build_corpus.py --selfcheck    # kiểm, không ghi file, không tốn tiền
python build_corpus.py                # → data/corpus.jsonl + data/questions.jsonl

python build_tier2.py --selfcheck     # kiểm 30 khoá vàng có thật
python build_tier2.py --review        # ⭐ in nguyên văn Điều vàng để SOÁT TAY
python build_tier2.py                 # → data/questions_tier2.jsonl
```

Kiểm chứng **offline, $0**, không gọi API — chạy được ngay sau khi dựng `data/`:

```powershell
python -m unittest discover -s tests -t .   # 177 test
python stats.py                             # số ngữ liệu, kết thúc bằng "self-check: OK"
python rescore_g2_lenient.py                # H-G2: tự kiểm A1 phải tái lập đúng 221
python gate_g2_prime.py                     # G2′: S1 0/674 · S2 0/18.688 · F1′ · F2′
python analyse_d2.py                        # chấm lại Arm A′ theo luật đã đăng ký
```

Đổi model bằng **biến môi trường**, không sửa code:

```powershell
$env:AUDITOR_MODEL = "gemini-2.5-pro"    # ghi thẳng vào run_manifest.json
```

---

## 14. Lịch sử đăng ký trước

Bố cục file ở [mục 3](#3-bản-đồ-repo). Bảng dưới là **commit tạo ra từng văn bản**, lấy
bằng `git log --diff-filter=A`. Mọi dòng đều **trước trial của chính thí nghiệm đó**.

### P-D1

| Commit | Thời điểm | Nội dung |
|---|---|---|
| `459d96c` | 22/08 00:55 | đăng ký gốc — H1/H2/H3, luật nhiễu, trần chi |
| `76e3581` | 23/08 13:50 | **sửa 1** — Arm C (LLM-judge) + H4 làm kết quả chính |
| `3aab38e` | 23/08 14:00 | **sửa 2** — chỉ số FB (chặn nhầm): đo *cái giá* của cổng |
| `79d47d7` | 23/08 14:08 | **sửa 3** — E1 (tách từ, $0) + E2 (thang model có điều kiện) |
| `05f9e4b` | 23/08 14:20 | **sửa 4** — Tầng 2 + phát hiện về ranh giới phương pháp |
| `4f33a30` | 24/08 08:28 | **sửa 5** — toàn vẹn kho; các tầng chốt ở 301/299/299 = 899 |
| `2335b38` | 24/08 21:29 | **sửa 6** — lô thử token; hợp đồng judge của Arm C |

### P-D2 — prompt cho phép từ chối

| Commit | Thời điểm | Nội dung |
|---|---|---|
| `6b28cb9` | 26/08 18:30 | đăng ký gốc — H-A1…H-A4, H-G2, `max(2×nhiễu, δ_min)` |
| `8eb5f06` | 26/08 20:15 | **sửa 1** — đăng ký G2′ trước khi nó chạm bản ghi nào |
| `4fd8057` | 26/08 20:18 | **sửa 2** — tự kiểm S1 trượt 453/674, sửa đặc tả G2′ |
| `28fbaa0` | 26/08 20:24 | **sửa 3** — chuẩn hoá marker phải áp cho **cả hai** phía |
| `d26f659` | 26/08 20:26 | **sửa 4** — `joined_full` phải tái tạo nguyên văn; **chốt: hết vá** |

Ba bản sửa 02–04 đều do tự kiểm **S1** kích hoạt, và cả ba đều xảy ra **trước khi**
một con số giả thuyết nào được sinh ra — chương trình `return` ở S1. Xem
[`RESULTS-D2.md`](RESULTS-D2.md) §12.

---

## 15. Vì sao dự án này tồn tại

**Kế thừa kỷ luật đo** từ [`ai-code-auditor`](../ai-code-auditor) — đăng ký trước,
sàn nhiễu, cổng tất định thay cho LLM chấm LLM. Cùng bộ khung, đổi miền:

```
auditor:  kho code  → grep (TẤT ĐỊNH)      → LLM → cổng → đo
D1:       kho luật  → truy hồi (XÁC SUẤT)  → LLM → cổng → đo
```

Khác biệt thật: `grep` hoặc tìm thấy hoặc không. Truy hồi là xác suất — sinh ra cả
một mặt hỏng mới. **Đó là lý do `R@5` tồn tại.**

Và một mẫu, ba lần dùng:

| | Thứ bị chặn |
|---|---|
| `ai-code-auditor` | finding không chỉ được file/dòng/bằng chứng có thật |
| **D1** | câu trả lời không chỉ được đoạn luật gốc, hoặc chỉ sai văn bản |

---

## Nguồn

- [Deceptive Grounding: Entity Attribution Failure in Clinical RAG](https://arxiv.org/abs/2607.09349) — arXiv 2607.09349, 7/2026
- [`undertheseanlp/UTS_VLC`](https://huggingface.co/datasets/undertheseanlp/UTS_VLC) — MIT, đối chiếu vbpl.vn
- [vbpl.vn](https://vbpl.vn) — CSDL quốc gia về pháp luật, Bộ Tư pháp
- [Luật số 134/2025/QH15 về Trí tuệ nhân tạo](https://english.luatvietnam.vn/law-no-134-2025-qh15-dated-december-10-2025-of-the-national-assembly-on-artificial-intelligence-422299-doc1.html) — hiệu lực 01/03/2026
- [`underthesea`](https://github.com/undertheseanlp/underthesea) — tách từ tiếng Việt
