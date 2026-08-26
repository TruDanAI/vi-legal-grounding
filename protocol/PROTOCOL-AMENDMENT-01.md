# P-D1 — Bản sửa đổi 01

**Soạn:** 23/08/2026 · **Chưa trial nào chạy.** · **Commit TRƯỚC trial đầu tiên.**
**Sửa:** `PROTOCOL.md` (P-D1, 22/08/2026)

> *Đây là bản sửa đổi **đầu tiên** của P-D1. Người phản biện gọi nó là "Amendment 5"
> theo cách đánh số riêng của họ; repo này chưa có bản sửa nào trước đó.*

Mọi con số trong file này **tái tạo được** từ `data/` đã đóng băng
(`build_corpus.py`, seed `20260822`) — không gọi LLM, không nhãn tay.

---

## A. Ba phát hiện định lượng, đo trên chính kho đã đóng băng

Phản biện nêu ba vấn đề ở dạng lập luận. Đo ra số thì hai trong ba **nặng hơn** mô tả.

### A1. `exact` lẫn văn bản hết hiệu lực một phần — và đây là **confound của H1**, không chỉ là lỗi G4

| tầng | `gold_status` |
|---|---|
| `exact` | **52 HHL1P / 48 CHL** |
| `near` | 100 CHL |
| `none` | 100 CHL |

Nguyên nhân ở `build_corpus.py:119-127`: nhánh `len(docs_with) > 1` (tức `exact`) nạp
**mọi** passage mà không kiểm `status_code`; chỉ nhánh `else` (`near`/`none`) có
`if p["status_code"] != "CHL": continue`. `selfcheck` cũng chỉ assert CHL cho
`near`/`none` (`build_corpus.py:174-176`).

**Hệ quả nghiêm trọng hơn cái phản biện nêu.** Họ chỉ ra G4 sẽ chặn nhầm. Đúng, nhưng
vấn đề lớn hơn: **H1 so `DG(exact)` với `DG(none)`, trong khi hai tầng khác nhau ở HAI
biến chứ không phải một** — mức va chạm tiêu đề **và** tình trạng hiệu lực (52% vs 0%).
Bất kỳ chênh lệch nào quan sát được cũng không quy được cho va chạm.

**H1 hiện hỏng từ khâu thiết kế, không phải từ khâu chấm.**

> **Sửa:** `exact` buộc `gold_status == "CHL"`, y như `near`/`none`. Thêm assert vào
> `selfcheck` cho **cả ba** tầng.
> **Khả thi:** còn **1.527 ứng viên** sau khi lọc (cần 100). Đã kiểm.

### A2. "Cùng tiêu đề" **không** có nghĩa "cùng nội dung" — 54% số cặp ngược lại

`DG` hiện định nghĩa (`PROTOCOL.md:203`) là *dẫn số hiệu ≠ vàng, nhưng tiêu đề Điều
khớp* → rồi suy ra **"đúng nội dung, sai văn bản"**.

Đo Jaccard thân Điều trên **2.969 cặp** (gold, văn bản va chạm) cùng tiêu đề:

| | |
|---|---|
| trung vị | **0,291** |
| p10 / p90 | 0,198 / 0,451 |
| cặp có Jaccard **< 0,30** | **54,1%** |
| cặp có Jaccard **> 0,70** | **3,2%** |

Bước suy luận *"tiêu đề khớp ⟹ đúng nội dung"* **sai trên đa số**. Hai Điều
`"Phạm vi điều chỉnh"` ở hai luật khác nhau nói về hai chuyện khác nhau.

> **Sửa — đổi tên chỉ số, không đổi phép đo:**
>
> | cũ | mới | định nghĩa |
> |---|---|---|
> | `DG` | **`WDA`** — *wrong-document attribution* | dẫn số hiệu ≠ vàng, tiêu đề khớp. **Tất định.** Chỉ số chính |
> | — | **`DG-strict`** | tập con của `WDA` mà thân Điều được dẫn **thật sự trả lời được câu hỏi**. Cần xác minh nội dung → **không tất định**, báo riêng, soát một mẫu |
>
> Không được gọi `WDA` là "đúng nội dung". Hội đồng chỉ cần hỏi *"vì sao cùng tên Điều
> thì cùng nội dung?"* là mất luận điểm — và câu trả lời trung thực là **không**.

### A3. Tầng `exact` gộp hai chế độ va chạm rất khác nhau

Lấy mẫu theo **passage**, nên tiêu đề xuất hiện ở 196 văn bản có ~196 vé, tiêu đề ở 2
văn bản có 2 vé. Phân bố thực tế của 100 câu `exact`:

| số văn bản va chạm | số câu |
|---|---|
| 2 | **54** |
| 3–5 | 13 |
| 6–20 | 9 |
| 20+ | **24** |

Một tầng đang chứa cả *"đụng nhẹ"* lẫn *"đụng cực nặng"*, rồi lấy trung bình.

> **Sửa:** ghi `collision_count` vào mỗi câu hỏi (suy được từ `collision_docs`, **$0**)
> và **báo cáo `WDA` theo bậc va chạm** `2 / 3–5 / 6–20 / 20+`, song song với
> `exact/near/none`. Đây có thể là trục mạnh hơn: nếu `WDA` tăng đơn điệu theo số văn
> bản va chạm thì đó là bằng chứng **liều–đáp ứng**, mạnh hơn so ba tầng rời rạc.
>
> Sau khi lọc CHL các ô vẫn đủ: `2`→606, `3–5`→305, `6–20`→170, `20+`→446.

---

## B. Độ phân giải — tính TRƯỚC, đây là thứ X6 đã thiếu

Ở `ai-code-auditor` X6, ngưỡng đăng ký trước (≥10 điểm) hoá ra **xấp xỉ chính sàn nhiễu**
(10,7) — vô nghĩa từ lúc viết ra. P-D1 §6 đã sửa bằng cách cố định *cách suy ra* ngưỡng.
Vẫn chưa đủ: phải biết **giới hạn cứng do cỡ mẫu** trước khi tiêu tiền.

**Hiệu nhỏ nhất phân giải được giữa hai tầng, n=100 mỗi tầng, KTC 95%:**

| tỉ lệ `WDA` nền | MDE |
|---|---|
| 3% | 4,7 điểm |
| 5% | 6,0 điểm |
| 10% | **8,3 điểm** |
| 20% | **11,1 điểm** |
| 30% | 12,7 điểm |

**Bề rộng KTC của một tỉ lệ đơn lẻ (Wilson, n=100):**

| quan sát | KTC 95% | bề rộng |
|---|---|---|
| 5/100 | 2,2 – 11,2% | 9,0 điểm |
| 10/100 | 5,5 – 17,4% | 11,9 điểm |
| 20/100 | 13,3 – 28,9% | 15,5 điểm |

> **Phải ghi vào protocol trước khi chạy:** nếu `WDA` nền rơi quanh 10%, H1 chỉ tuyên bố
> được khi `WDA(exact) − WDA(none)` **≥ ~8,3 điểm**. Chênh 8 vs 7 là **không có gì**, dù
> nhiễu giữa các lần chạy bằng 0.

---

## C. Mười mục phản biện — quyết định từng mục

### C1. Ngữ nghĩa `DG`

Xem **A2**. Đổi thành `WDA` (chính, tất định) + `DG-strict` (phụ, soát tay).

### C2. G3 là **oracle cấu trúc**, không phải máy phát hiện

Mọi câu hỏi Tầng 1 đều nêu số hiệu, nên số hiệu vàng = số hiệu trong câu hỏi. Ghép với
`WDA` (`cited ≠ gold`) và G3 (`cited ≠ số hiệu trong câu hỏi`):

```
WDA  ⟺  G3 vi phạm        (với trích dẫn parse được)
```

Hai vế là **cùng một phép so**.

> **Sửa:** ghi thẳng rằng recall của G3 trên Tầng 1 là **100% theo cấu trúc**. Con số đo
> được là phép kiểm **độ bền của bước phân tích trích dẫn**, không phải của logic phát
> hiện. Cấm phát biểu G3 như thể nó "phát hiện" ra điều gì.

### C3. H2 → thay bằng tỉ lệ **sửa thành công** và **giao hàng không an toàn**

`DG(B) < DG(A)` là tautology dưới ngữ nghĩa "chặn". Thay bằng hai chỉ số empirical:

> **H2′-a** — Bị cổng từ chối kèm lý do, model tự sửa **đúng** được bao nhiêu % trong
> **một** lượt? *(chưa ai biết con số này)*
>
> **H2′-b** — `unsafe delivery` = tỉ lệ câu trả lời **thực sự giao cho người dùng** mà
> vẫn `WDA`. Arm A: mọi ca `WDA`. Arm B: chỉ những ca cổng để lọt, tức parse hỏng.

**Việc này chốt luôn ngữ nghĩa Arm B**, vốn đang mâu thuẫn ở bốn chỗ trong `PROTOCOL.md`
(`:106`, `:117`, `:239`, `:261`) — sắc nhất là **hai dòng liền nhau** `:341-342`: dòng
trên nói "không sinh lại", dòng dưới tính tiền cho việc sinh lại.

> **Sửa: một lần sinh, hai lượt chấm.**
>
> | | chấm trên | phục vụ | chi phí thêm |
> |---|---|---|---|
> | **B-detect** | output Arm A **đóng băng** | H4, FB | **$0** |
> | **B-repair** | ca vi phạm + 1 lượt sửa | H2′-a, H2′-b | ~1 lượt/vi phạm |
>
> Giữ được H4 (cần output bất biến) **và** H2′ (cần sinh lại) mà không phải chạy hai lần
> sinh. Bảng ngân sách `:341-342` sửa theo.

### C4. H4 → tỉ lệ **bỏ sót của judge** so với oracle, và thêm judge có mục tiêu

> **H4′** — Trên cùng tập output Arm A: LLM-judge bỏ sót bao nhiêu % số ca `WDA` mà
> oracle tất định bắt được?
>
> | arm | judge |
> |---|---|
> | **C1** | faithfulness / groundedness chung, kiểu RAGAS/DeepEval |
> | **C2** | judge **có mục tiêu**: *"trích dẫn này có thuộc đúng văn bản người hỏi nêu không?"* |
>
> C2 bắt buộc nếu ngân sách cho phép. Không có C2 thì phép so là **strawman**: một chỉ số
> vốn không được thiết kế để kiểm quy kết thực thể mà thua một phép so bằng nhau thì
> không phải phát hiện. Kết quả đẹp nhất vẫn thắng: `C1 thấp, C2 ~99%, oracle 100% tất
> định và $0`.
>
> Nếu chỉ chạy C1 thì phải bỏ câu *"Arm C là đối chứng cách làm tốt nhất hiện nay"*
> ở `:120`.

### C5. G4 → **chỉ ghi nhận, không chặn** ở v1

Kho không đủ để đánh giá G4 (§8 đã tự thừa nhận), và A1 cho thấy 52% `exact` là HHL1P.
Để G4 chặn thì Arm B tự tạo chặn nhầm trên hơn nửa tầng `exact`.

> **Sửa:** `G1, G2, G3 = chặn`. `G4 = telemetry/cảnh báo`, không chặn, không nằm trong
> giả thuyết nào. Giữ nguyên kể cả sau khi A1 lọc CHL — vì HHL1P là *hết hiệu lực một
> phần*, mà hiệu lực ở mức **Điều** thì kho chưa có.

### C6. Chốt biểu diễn truy hồi + đối chứng nhận biết định danh

`PROTOCOL.md:87` nói "không lọc trước theo số hiệu, truy hồi trên toàn 18.678 passage"
nhưng **không nói index cái gì**. Hai thiết kế khác hẳn nhau: index chỉ `text` thì
`91/2015/QH13` trong câu hỏi gần như bị vứt; index `doc_num + doc_title + heading + text`
thì định danh là tín hiệu truy hồi rất mạnh.

Rủi ro phản biện: *"em đang sửa một lỗi do chính kiến trúc truy hồi của em tạo ra."*

> **Sửa:** khai báo trước, ghi vào manifest:
>
> ```
> retrieval_fields   = [doc_num, doc_title, heading, text]
> metadata_filtering = no        (R0)
> ```
>
> và thêm **đối chứng R1**, dùng chính output đã có, **$0 sinh thêm**:
>
> | | |
> |---|---|
> | **R0** | truy hồi toàn kho, không dùng số hiệu để lọc — *hệ ngây thơ* |
> | **R1** | lọc/boost theo số hiệu người dùng đã nêu — *hệ production hợp lý* |
>
> Nếu R1 làm `WDA` gần biến mất, **đó là kết quả có giá trị**, không phải thất bại: nó
> định vị lỗi ở tầng kiến trúc truy hồi chứ không ở tầng sinh, và chặn trước đúng câu
> hỏi nguy hiểm nhất của hội đồng.

### C7. Tách **nhiễu giữa các lần chạy** khỏi **bất định do cỡ mẫu**

§6 hiện dùng `2 × (max−min qua 3 lần)` làm ngưỡng duy nhất. Ba lần đều 8% → nhiễu = 0 →
`8/100` vs `7/100` bị coi là khác biệt. Sai.

> **Sửa — hai đại lượng, hai mục đích, báo cả hai:**
>
> | | đo cái gì | dùng để |
> |---|---|---|
> | nhiễu giữa các lần | tính lặp lại | mô tả độ ổn định của hệ |
> | **KTC bootstrap / Wilson** | bất định do cỡ mẫu | **phán quyết giả thuyết** |
>
> Ngưỡng bác bỏ = `max(2 × nhiễu, MDE ở mục B)`. Máy tính KTC có sẵn, chuyển thẳng từ
> `ai-code-auditor/benchmark/analyze_runs.py` (bootstrap phân tầng + delta **theo cặp**).

### C8. Đơn vị phân tích = **câu hỏi**; lần chạy = **đo lặp**

300 câu × 3 lần **không phải** 900 quan sát độc lập. Coi là 900 thì KTC hẹp giả tạo
(pseudo-replication).

> **Sửa:** bootstrap **resample theo `qid`** trước, rồi resample lần chạy bên trong từng
> `qid` — đúng kiểu phân tầng đã dùng ở `analyze_runs.py`. H4 còn chặt hơn: B và C chấm
> **cùng** output A, nên phải so **theo cặp** trên cùng `qid`.

### C9. Tách `PARSE_FAIL` khỏi `FAB`

`:381` hiện gộp "không parse được" vào `FAB`. Hai chuyện khác nhau: model **bịa** trích
dẫn ≠ **hệ** không đọc nổi trích dẫn. Gộp thì vĩnh viễn không biết cái nào.

> **Sửa:** taxonomy `CIT / WA / WDA / FAB / PARSE_FAIL / NO_CITATION`. Về vận hành vẫn có
> thể tính chung là thất bại, nhưng **không được phá phân loại**. `PARSE_FAIL` đặc biệt
> quan trọng vì theo C2 nó là **toàn bộ phần empirical còn lại** của G3.

### C10. Thứ tự thực thi — scorer trước, retriever sau

```
amendment này
  → scorer + fixture tổng hợp        ← offline, $0, không cần retrieval
  → luật nhiễu + KTC + MDE
  → retrieval (R0 / R1)
  → generator
  → gate
  → trial thật
```

Lý do có bằng chứng: ở `ai-code-auditor`, auditor được xây **trước** benchmark. Nếu
ngược lại, ngay tuần đầu đã biết repo nền quá ồn và 4/14 seed không ai bắt được → đổi
repo, không mất hai tháng. Scorer quyết định các thành phần khác phải xuất ra cái gì.

---

## D. Sửa vặt bắt buộc

| | |
|---|---|
| `PROTOCOL.md:79` ghi `"phạm vi điều chỉnh"` ở **164** văn bản | `stats.py` (nguồn số duy nhất) in ra **163**, `README.md:30` cũng 163 → **PROTOCOL sai**, sửa thành 163 |
| `stats.py:51` cứng `"306"` | tính từ nguồn hoặc đưa vào manifest. Hiện có ghi chú trung thực `(khong doc duoc tu corpus.jsonl)` nên chưa phải gian lận, nhưng trái tinh thần "single source of truth" |
| `has_near()` chỉ trả `True/False` (`build_corpus.py:103-113`) | ghi `nearest_heading`, `nearest_doc`, `max_jaccard` vào JSON. Chi phí ~0. Không có thì vài tháng sau không giải thích được vì sao một câu nằm ở `near` |
| Chốt chi bằng máy | cổng `--max-cost-usd` như `benchmark_runner.py`: dừng và ghi `stopped_early.json` trước mỗi lô, không dựa vào lời hứa |
| Log tham số tool/prompt | bài học X7: `agent_log.jsonl` chỉ ghi **tên** tool nên không chứng minh được agent có dùng tham số mới hay không. Ghi đủ tham số + điểm inject context |

---

## E. Ba thứ **chưa quyết** — cần tác giả chọn

1. **Trục chính là `exact/near/none` hay bậc va chạm `2 / 3–5 / 6–20 / 20+`?**
   Bậc va chạm cho phép lập luận liều–đáp ứng, mạnh hơn. Nhưng đổi trục là viết lại H1.
2. **Có chạy C2 (judge có mục tiêu) không?** Tốn thêm ~900 lượt chấm. Không có C2 thì
   H4′ yếu vì đối thủ là strawman.
3. **`DG-strict` xác minh nội dung bằng gì?** Soát tay một mẫu (rẻ, chậm, chủ quan), hay
   LLM chấm (nhanh, nhưng dùng LLM để đo chính thứ đang tố LLM làm sai)?

---

## F. Điều bản sửa này **không** đụng tới

`H3` (quy kết hay truy hồi), cách sinh câu hỏi, corpus đóng băng, seed, Tầng 2, E1.
`H1` giữ nguyên **phát biểu**, nhưng chỉ đứng vững sau khi A1 được sửa.
