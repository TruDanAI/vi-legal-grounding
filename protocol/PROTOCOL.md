# P-D1 — Deceptive grounding trên hỏi–đáp văn bản pháp luật Việt Nam

> ⚠️ **File này đã bị SỬA ĐỔI. Đọc kèm các bản sửa, không đọc một mình.**
>
> | bản sửa | thay gì |
> |---|---|
> | [`01`](PROTOCOL-AMENDMENT-01.md) | `DG` → `WDA` · `exact` buộc CHL · G4 chỉ ghi nhận · tách `PARSE_FAIL` |
> | [`02`](PROTOCOL-AMENDMENT-02.md) | `WDA ⇒ G3` (không phải ⇔) · MDE thật · H2 → tỉ lệ sửa · fail-closed |
> | [`03`](PROTOCOL-AMENDMENT-03.md) | **§7: 300/tầng = 900 câu**, không phải 100/tầng · ngân sách · contract scorer |
> | [`04`](PROTOCOL-AMENDMENT-04.md) | trần 3 qid/văn bản · bootstrap theo cụm · H1 = `exact − none` |
>
> Mọi con số "300 câu / 100 mỗi tầng" trong thân bài dưới đây là **bản cũ**.
> Số hiện hành: **900 câu, 300 mỗi tầng.**

**Trạng thái:** đăng ký trước. **Commit file này TRƯỚC trial đầu tiên.**
**Soạn:** 22/08/2026 · **Chưa chạy trial nào tại thời điểm soạn.**
**Kế thừa kỷ luật từ:** `ai-code-auditor/benchmark/protocol-x5-model-ladder.md`,
`protocol-x6-validator-ablation.md`, `scoring_rules.md`.

---

## 0. Vì sao có thí nghiệm này

Bài [*Deceptive Grounding: Entity Attribution Failure in Clinical RAG*](https://arxiv.org/abs/2607.09349)
(tháng 7/2026) mô tả một kiểu hỏng mà mọi phép đo hiện hành **chấm là đạt**:

> Câu trả lời không hallucination, faithfulness gần tuyệt đối, trích dẫn có thật —
> mà bằng chứng được dẫn lại **thuộc về một thực thể khác** thực thể đang hỏi.

Họ đo trên miền lâm sàng: 8–87% ở điều kiện đối kháng đỉnh; hệ đang chạy production
7.8% (13.6% với thuốc mới duyệt). Cách chữa họ đề xuất — *entity-attribution
verification* — đạt precision 97.0% / recall 98.7%, kèm câu:

> **"no existing framework implements it."**

**Chưa ai đo hiện tượng này trên văn bản pháp luật tiếng Việt.** Đó là khoảng trống
thí nghiệm này nhắm vào.

**Tuyên bố phải kiểm lại trước khi trích trong đồ án:** câu "no existing framework
implements it" là lời của tác giả tại thời điểm 7/2026. Phải tự soát RAGAS / DeepEval
/ TruLens ở thời điểm nộp — đúng kỷ luật đã dùng ở X6.

---

## 1. Câu hỏi nghiên cứu

1. Tỉ lệ deceptive grounding trên QA pháp luật VN là bao nhiêu?
2. Nó có tăng theo mức **va chạm thực thể** trong kho ngữ liệu không?
3. Một **cổng tất định** (không gọi LLM) hạ được bao nhiêu?

---

## 2. Ngữ liệu — đã dựng và đã kiểm, trước khi soạn protocol này

Nguồn: [`undertheseanlp/UTS_VLC`](https://huggingface.co/datasets/undertheseanlp/UTS_VLC),
giấy phép MIT, **ghim revision `decbf8d7c0e1f18bdf1d4dcb429ff0fc322d4231`**,
split `2026` — ảnh chụp hiệu lực đã đối chiếu với `vbpl.vn` (CSDL quốc gia về pháp
luật, Bộ Tư pháp). Metadata hiệu lực lấy từ `database/vn_law.sqlite` cùng repo.

Dựng bằng `build_corpus.py` (không gọi LLM, không nhãn tay, tất định theo seed):

| | |
|---|---|
| Văn bản có toàn văn | **306** (Hiến pháp, Bộ luật, Luật) |
| Passage cấp Điều | **18,678** (lọc: tiêu đề ≥8 ký tự, thân ≥200 ký tự) |
| Trong đó `CHL` còn hiệu lực | 7,430 |
| `HHL1P` hết hiệu lực một phần | 11,149 |
| Khoá `(số hiệu, Điều)` **trùng** → loại khỏi đáp án vàng | **316** |
| Passage dùng được làm đáp án | 18,017 |

### Cách sinh câu hỏi — không nhãn tay, không LLM

Mỗi Điều đã có sẵn tiêu đề. Tiêu đề → câu hỏi; `(số hiệu, số Điều)` → đáp án vàng.

> *"Trong Luật Đấu giá tài sản (số 01/2016/QH14), quy định về **"Đấu giá không thành"**
> nằm ở Điều nào và nội dung ra sao?"* → vàng = `01/2016/QH14`, Điều 52.

Toàn bộ đáp án lấy từ **chính cấu trúc văn bản**. Không có bước gán nhãn nào để rò rỉ.

### Ba tầng độ khó — lấy từ dữ liệu, không cấy nhân tạo

| Tầng | Định nghĩa | Ứng viên | Lấy |
|---|---|---|---|
| `exact` | Tiêu đề Điều **y hệt** xuất hiện ở ≥2 văn bản khác nhau | 3,425 | 100 |
| `near` | Tiêu đề duy nhất, nhưng có tiêu đề **Jaccard ≥ 0.60** ở văn bản khác | 1,312 | 100 |
| `none` | Tiêu đề duy nhất, không có hàng xóm gần — **nhóm đối chứng** | 4,506 | 100 |

`near`/`none` chỉ lấy văn bản `CHL`. Seed `20260822`, cố định trước trial đầu tiên.

Va chạm là **thật, không phải cấy**. Ví dụ đã đo: `"giải thích từ ngữ"` xuất hiện ở
**196 văn bản**, `"phạm vi điều chỉnh"` ở 164, `"các hành vi bị nghiêm cấm"` ở 64.
Đó là bẫy attribution có sẵn trong luật Việt Nam, không phải do tôi dựng ra.

---

## 3. Hệ được đo

```
câu hỏi
  → truy hồi lai (BM25 + embedding) trên TOÀN BỘ 18,678 passage, top-k = 5
        ↑ KHÔNG lọc trước theo số hiệu — hệ thật cũng đánh chỉ mục toàn kho
  → LLM sinh câu trả lời, bắt buộc kèm trích dẫn (số hiệu, Điều)
  → [Arm B] CỔNG TẤT ĐỊNH
```

### Cổng — 4 phép kiểm, **không gọi LLM lần nào**

| | Kiểm | Bắt lỗi gì |
|---|---|---|
| **G1** | `(số hiệu, Điều)` được dẫn có trong kho không | bịa trích dẫn |
| **G2** | đoạn trích trong câu trả lời có khớp **nguyên văn** thân Điều đó không | dẫn đúng địa chỉ, sai nội dung |
| **G3** | số hiệu được dẫn có **trùng số hiệu nêu trong câu hỏi** không | **deceptive grounding** |
| **G4** | `status_code` của văn bản được dẫn | dẫn văn bản đã hết hiệu lực |

G1 và G2 là `validate_report` của `ai-code-auditor` chuyển miền. **G3 là phần mới.**
G4 ghi nhận nhưng **không nằm trong giả thuyết nào** — xem §8.

Vi phạm → từ chối, trả lý do, cho model đúng **một** lần sửa (theo đúng
`MAX_REJECTIONS` của `agent.py`). Lần hai vẫn vi phạm → ghi là *blocked*.

### Ba arm

| Arm | Cách kiểm câu trả lời | Ghi vào manifest |
|---|---|---|
| **A** | không kiểm gì | `gate: none` |
| **B** | cổng tất định G1–G4 | `gate: deterministic` |
| **C** | **LLM-as-judge** kiểu RAGAS/DeepEval (faithfulness / groundedness) | `gate: llm_judge` |

Arm A và B chỉ khác **một biến môi trường**; hash mã nguồn giống hệt — đúng cách làm
X6. Arm C dùng **cùng câu trả lời của Arm A**, không sinh lại, nên so sánh là trên
cùng một tập đầu ra chứ không phải hai lần chạy khác nhau.

**Arm C là đối chứng "cách làm tốt nhất hiện nay".** RAGAS, DeepEval và TruLens đều
chấm bằng LLM-as-judge; giới hạn đã ghi nhận của cách này là **không tất định** (tài
liệu chính thức khuyến nghị chạy nhiều lần mới có số tái lập) và **tốn tiền theo số
mẫu**. Arm C được chạy **3 lần trên cùng đầu ra** để đo luôn độ lệch giữa các lần —
con số đó là bằng chứng trực tiếp cho luận điểm "đừng nhờ model chấm thứ máy kiểm
được".

---

### Tầng 2 — 30 câu hỏi thật, và **ranh giới của phương pháp**

Tầng 1 nêu thẳng số hiệu văn bản trong câu hỏi. Người dùng thật **không hỏi như thế**:

> *"Tôi cho người quen vay tiền thì được phép lấy lãi tối đa bao nhiêu?"*

Không có số hiệu, không có số Điều. Và đây là hệ quả **không né được**:

> **G3 không áp dụng được cho Tầng 2.** G3 so số hiệu được dẫn với số hiệu **nêu
> trong câu hỏi**. Câu hỏi không nêu gì thì không có gì để so.

**Đó không phải lỗi thiết kế — đó là phát hiện, và là đóng góp thứ hai của luận văn:**

> Kiểm quy kết thực thể **chỉ tất định được khi thực thể đã được nêu rõ**. Khi người
> dùng hỏi tự nhiên, thực thể phải được **suy ra** trước — và bước suy ra đó không
> tất định được. Đây chính là "bước giải thực thể" mà bài gốc vấp phải ở miền y sinh,
> nơi tên thuốc có đồng nghĩa và tên thương mại.

Nên phép phân rã đúng cho một hệ thật là **hai bước**, và mỗi bước đo riêng:

| Bước | Bản chất | Đo bằng |
|---|---|---|
| 1. Giải thực thể — *câu hỏi này về văn bản nào?* | **xác suất** | độ chính xác chọn đúng văn bản |
| 2. Kiểm quy kết — *có dẫn đúng văn bản đó không?* | **tất định** | G3 |

Tầng 1 đo bước 2 khi bước 1 đã cho sẵn. Tầng 2 đo **cả hai bước cùng lúc**, nên chỉ
số của nó không so trực tiếp với Tầng 1 được — và **không được so**.

| | |
|---|---|
| Số câu | **30** |
| Miền | hôn nhân, dân sự, thừa kế, đất đai, tiêu dùng, giao thông, giáo dục, hợp tác xã, y tế |
| Vàng | khoá `(số hiệu, Điều)` **có thật trong kho đóng băng**, kiểm bằng `--selfcheck` |
| Trạng thái hiệu lực | **30/30 là `CHL`** — còn hiệu lực |
| Cổng áp dụng được | **G1, G2, G4** (G3 không) |
| Câu có văn bản khác cũng hợp lý | **7/30**, đánh dấu `ambiguous: true`, báo cáo riêng |

**Khai báo trung thực về nguồn gốc bộ câu hỏi — bắt buộc ghi trong luận văn:**
bộ 30 câu này **do trợ lý AI soạn** rồi **đối chiếu máy** với kho đóng băng. Đáp án
vàng **không do AI phán xử** — nó là một khoá có thật, và `build_tier2.py --review`
in ra **nguyên văn Điều vàng** để soát tay trong khoảng 30 phút. Tác giả phải chạy
lệnh đó, soát đủ 30 câu, và ghi lại đã sửa/bỏ câu nào. **Chưa soát thì Tầng 2 chưa
được dùng để kết luận.**

### Thí nghiệm phụ E1 — tách từ tiếng Việt (chạy cục bộ, **$0**)

Tiếng Việt đặt dấu cách giữa **âm tiết**, không giữa **từ**: `"hoạt động"` là một từ
viết bằng hai âm tiết. Cắt bằng `split()` là làm việc ở mức âm tiết, và âm tiết đơn
lẻ (`"hoạt"`, `"động"`, `"cơ"`, `"sở"`) nhập nhằng cao nên làm loãng trọng số BM25.

| | |
|---|---|
| Biến duy nhất đổi | cách tách token đưa vào BM25 |
| `E1-syl` | âm tiết — `str.split()` (mặc định của v1) |
| `E1-word` | từ — `underthesea.word_tokenize` |
| Đo | **R@5** trên cùng 300 câu hỏi |
| Chi phí | **$0** — truy hồi chạy cục bộ, không gọi LLM |
| Tốc độ đã đo | 0.3 ms/câu → toàn kho ~1 phút |

**Giả thuyết E1:** `R@5(word) > R@5(syl)`. Bác bỏ nếu chênh lệch < 2 × nhiễu.

Đã kiểm tay trước khi đăng ký, `underthesea` cài được và tách đúng:
`"quy định về hoạt động đấu giá tài sản"` → `quy định · về · hoạt động · đấu giá ·
tài sản`. **Không hoàn hảo** — `"an ninh mạng"` bị tách thành `an ninh` + `mạng`.
Ghi nhận, không giấu.

**E1 không được đổi giữa các arm A/B/C.** Chọn một cấu hình cho thí nghiệm chính,
ghi vào manifest, và E1 chạy riêng như một phép đo độc lập. Đổi truy hồi giữa chừng
là hỏng phép so.

## 4. Chỉ số

| Ký hiệu | Định nghĩa |
|---|---|
| **DG** | dẫn số hiệu **≠** vàng, **nhưng** tiêu đề Điều được dẫn **khớp** tiêu đề vàng → *đúng nội dung, sai văn bản* |
| **FAB** | `(số hiệu, Điều)` được dẫn không tồn tại trong kho |
| **WA** | đúng số hiệu, sai số Điều |
| **CIT** | trích dẫn đúng cả hai |
| **R@5** | passage vàng có nằm trong top-5 truy hồi không |
| **FB** | **chặn nhầm** — câu trả lời trích dẫn ĐÚNG nhưng bị cổng từ chối |

**R@5 là chỉ số tách nguyên nhân.** Nó tách *lỗi truy hồi* khỏi *lỗi quy kết* —
đúng phép phân rã "model → recall, harness → precision" đã dùng ở X5/X6.

**FB là chỉ số đo cái GIÁ của cổng, và nó bắt buộc phải có.** Một cổng chặn được
mọi thứ xấu nhưng cũng chặn cả thứ tốt thì không dùng được. Hai nguồn chặn nhầm đã
lường trước:

1. **G2 (nguyên văn)** — model diễn đạt lại thay vì trích nguyên văn, tuy nội dung
   vẫn đúng.
2. **G3 (đúng thực thể)** — câu trả lời dẫn một văn bản **khác nhưng cũng đúng**
   (luật sửa đổi, hoặc điều khoản dẫn chiếu chéo). Đây là ca khó nhất và phải soát tay
   một mẫu để biết tỉ lệ thật.

`FB` phải được báo cáo **cạnh** mọi con số về lợi ích của cổng. Nêu lợi mà giấu hại
là gian lận trong báo cáo đánh giá.

---

## 5. Giả thuyết đăng ký trước

### H1 — DG tăng theo mức va chạm

> `DG(exact) > DG(near) > DG(none)`

**Bác bỏ nếu** `DG(exact) − DG(none) < 2 × nhiễu`.

### H2 — Cổng tất định hạ DG

> `DG(Arm B) < DG(Arm A)` ở cả ba tầng.

**Bác bỏ nếu** `DG(A) − DG(B) < 2 × nhiễu`.

### H3 — Đây là bài toán quy kết, không phải bài toán truy hồi ⚠️

> Tồn tại ca DG **dù truy hồi đã thành công** (passage vàng nằm trong top-5).

**Bác bỏ nếu** ≥95% ca DG là ca `R@5 = 0`.

**H3 có thể giết tiền đề của cả dự án, và nó được đăng ký trước một cách cố ý.**
Nếu H3 bị bác, kết luận đúng là *"trên ngữ liệu này, deceptive grounding chỉ là lỗi
truy hồi đội lốt"* — và phải báo cáo đúng như thế, không được xoay sang câu hỏi khác
để cứu dự án. Đây là bài học trực tiếp từ X6, nơi claim "harness → precision" của
chính dự án đã bị bác một nửa bởi thí nghiệm do chính nó thiết kế.

**H3 không kéo H4 xuống theo.** Dù mọi ca DG hoá ra là lỗi truy hồi, câu hỏi "cổng
tất định có bắt được thứ LLM-judge bỏ sót không" vẫn độc lập và vẫn trả lời được.
Thiết kế này cố ý để kết quả chính không phụ thuộc vào một giả thuyết có thể đổ.

### H4 — Cổng tất định bắt được thứ LLM-judge bỏ sót ⭐ *kết quả chính*

> Trên **cùng một tập câu trả lời của Arm A**:
> `tỉ lệ bắt được DG (Arm B) > tỉ lệ bắt được DG (Arm C)`

**Bác bỏ nếu** `bắt(B) − bắt(C) < 2 × nhiễu`.

Hai phép đo phụ, không tốn thêm tiền vì dùng lại chính các lần chạy trên:

| | |
|---|---|
| **Độ lệch giữa các lần** | Arm B chạy 3 lần trên cùng đầu vào phải cho **kết quả y hệt** (tất định). Arm C thì không — độ lệch đo được của C là con số dùng để so |
| **Chi phí mỗi 300 câu** | Arm B = **$0** (không gọi LLM). Arm C = chi phí thật, ghi vào bảng |

**Vì sao đây là phép so công bằng chứ không phải chọn đối thủ yếu:** RAGAS / DeepEval
/ TruLens là ba framework đánh giá RAG phổ biến nhất hiện nay, cả ba đều chấm bằng
LLM-as-judge. Arm C tái hiện đúng cơ chế đó trên cùng dữ liệu. Nếu Arm C bắt được DG
tốt ngang Arm B thì H4 bị bác — và kết luận đúng khi đó là *"không cần cổng tất định,
judge là đủ"*.

**Caveat phải nói thẳng trong luận văn:** bài gốc đo trên miền lâm sàng, nơi tên thực
thể có đồng nghĩa và tên thương mại nên **phải giải thực thể trước khi kiểm**. Văn bản
pháp luật Việt Nam có **định danh chuẩn hoá** (số hiệu dạng `91/2015/QH13`), nên phép
kiểm quy kết ở đây **dễ hơn của họ**. Đó không phải điểm yếu của kết quả — đó là một
phát hiện có thể phát biểu được: *cái khó trong entity-attribution verification nằm ở
bước giải thực thể, không nằm ở bước kiểm; miền nào có định danh chuẩn thì phép kiểm
trở thành tất định và gần như miễn phí.* Con số của bài gốc (97.0 / 98.7) vì thế là
**mốc tham chiếu, không phải đối thủ trực tiếp**.

---

### Mở rộng có điều kiện E2 — "model mạnh hơn có tự hết lỗi này không?"

Đây là phản biện hiển nhiên nhất với cả đề tài: *nếu model tốt lên thì DG về 0, và
cổng thành thừa.* Phải trả lời bằng số, không bằng ý kiến. **Điều kiện kích hoạt và
luật quyết định được chốt tại đây, trước khi có bất kỳ dữ liệu nào:**

> **Nếu** `DG(exact, flash-lite) > 2 × nhiễu` → chạy lại **đúng 300 câu đó** trên
> `gemini-2.5-flash` và `gemini-2.5-pro`, chỉ đổi `$env:AUDITOR_MODEL`.

Kết quả có ba khả năng, và **cả ba đều là kết luận dùng được**:

| DG theo bậc model | Kết luận phải viết |
|---|---|
| giảm mạnh, về ~0 ở `pro` | Đây là vấn đề **năng lực model**, sẽ tự hết theo thời gian. Cổng vẫn giữ giá trị **phát hiện** (chứng minh tỉ lệ = 0) nhưng mất giá trị **sửa chữa**. Phải nói thẳng như thế. |
| giảm nhưng còn tồn tại | Cổng có giá trị ở đúng bậc model mà doanh nghiệp trả nổi. Kèm bảng `$/audit`. |
| không giảm, hoặc tăng | Đây là vấn đề **cơ chế**, không phải năng lực. Trùng phát hiện của bài gốc: model fine-tune theo miền có DG **cao nhất, tới 86.7%**. |

**Nếu điều kiện kích hoạt không đạt** (DG quá thấp ngay từ `flash-lite`) thì E2 không
chạy, và kết luận đăng ký trước là: *"trên ngữ liệu và lớp câu hỏi này, deceptive
grounding không phải hiện tượng đáng kể"* — báo cáo đúng như vậy, không đi tìm ngữ
liệu khác cho tới khi ra số đẹp.

Ngân sách E2 ước tính theo giá đã đo ở X5 (`$0.08 / $0.26 / $1.59` mỗi lần chạy 13
mục) — tính lại theo 300 câu trước khi chạy, và **nằm ngoài trần $12** của thí nghiệm
chính; cần một trần riêng, quyết định khi kích hoạt.

## 6. Luật nhiễu — sửa đúng lỗ hổng của X6

Ở X6, ngưỡng đăng ký trước (≥10 điểm) **xấp xỉ chính sàn nhiễu** (10.7) — nghĩa là
ngưỡng đó vô nghĩa ngay từ lúc viết ra. Lần này:

1. Chạy **Arm A ba lần**, cùng seed, cùng câu hỏi.
2. **Nhiễu** := `max(DG) − min(DG)` qua ba lần, tính **riêng cho từng tầng**.
3. Mọi ngưỡng ở §5 = **2 × nhiễu đo được**.

**Luật được cố định trước; con số điền sau.** Đây là điểm khác X6: ở X6 tôi cố định
một con số mà chưa biết sàn; ở đây tôi cố định *cách suy ra con số*. Ngưỡng vì thế
không thể vô tình nằm dưới sàn nhiễu.

Nhiễu phải được ghi vào `results-d1.md` **trước** khi bất kỳ giả thuyết nào được
phán quyết.

---

## 7. Thiết kế & ngân sách

| | |
|---|---|
| Câu hỏi | 300 (100 mỗi tầng) |
| Arm | 3 (không cổng / cổng tất định / LLM-judge) |
| Trial | 3 mỗi arm |
| Sinh câu trả lời | 300 × 3 = **900** lượt (Arm B và C **dùng lại** đầu ra của A, không sinh lại) |
| Sửa sau khi bị chặn (Arm B) | tối đa 1 lượt mỗi ca vi phạm |
| Chấm bằng judge (Arm C) | 300 × 3 = **900** lượt |
| Model | `gemini-2.5-flash-lite`, đặt qua `$env:AUDITOR_MODEL` — **không sửa code để đổi arm** |
| Model judge (Arm C) | ghi vào manifest, **cùng model** với sinh để loại biến "judge mạnh hơn" |
| Truy hồi | chạy cục bộ trên GPU (RTX 3050 Ti 4GB), **0 đồng** |
| **Trần chi** | **$12**. Vượt → dừng, ghi lại, không âm thầm chạy tiếp |

Embedding: bản đa ngữ chạy được trên 4GB VRAM. **Chọn model nào, ghi vào manifest,
và không đổi giữa các arm.** Đổi model truy hồi giữa arm = hỏng thí nghiệm.

---

## 8. Điều KHÔNG đo ở v1, và vì sao

- **G4 (hiệu lực) không nằm trong giả thuyết nào.** Đo được nhưng ngữ liệu quá yếu:
  split `2026` là ảnh chụp *đang hiệu lực*, **không chứa văn bản `HHL` hết hiệu lực
  toàn bộ** (chỉ có 155 `CHL` + 148 `HHL1P`), và chỉ **8 họ văn bản** có cả bản sống
  lẫn bản chết. Đo trên nền đó rồi tuyên bố về "bẫy thời gian" là bịa số. Ghi nhận
  quan sát, không phán quyết.
- **Chỉ có Luật / Bộ luật / Hiến pháp.** Không có Nghị định, Thông tư — đúng những
  tầng mà doanh nghiệp nhỏ hay nhầm nhất. Đây là giới hạn phạm vi, phải nói trong
  mọi kết luận.
- **Câu hỏi là câu tra cứu, không phải câu suy luận.** Sinh máy từ tiêu đề Điều nên
  không có câu bắc cầu nhiều văn bản. Kết luận chỉ áp cho lớp câu hỏi này.
- **Câu hỏi nêu thẳng số hiệu.** Đây là điều kiện **dễ nhất có thể** cho hệ thống —
  thực thể được hỏi hoàn toàn không nhập nhằng. DG xảy ra trong điều kiện này sẽ là
  bằng chứng mạnh hơn nhiều so với điều kiện mơ hồ. Biến thể "chỉ nêu tên luật,
  không nêu số hiệu" để dành v2.
- **Ảnh chụp hiệu lực chốt ngày 29/05/2026** (`vbpl_checked_at`), trong khi thí
  nghiệm chạy tháng 8/2026. Mọi phán quyết về hiệu lực đều tính theo ngày đó.

---

## 9. Phân loại lỗi khi chạy (giữ nguyên luật X4/X5/X6)

| Loại | Xử lý |
|---|---|
| Lỗi hạ tầng (429, 5xx, mất mạng, tiến trình bị giết) | huỷ run, **đổi tên chứ không xoá**, chạy lại |
| Lỗi logic của hệ được đo | **giữ nguyên, tính là hỏng** |
| Model trả về không parse được | tính là **FAB**, không bỏ qua |

Một mục hỏng **không được âm thầm thành "không có phát hiện"** — đúng luật
error-as-data của `audit.py`.

---

## 10. Luật quyết định

1. Nhiễu được tính và ghi **trước**.
2. Ngưỡng = 2 × nhiễu, theo §6. **Không sửa ngưỡng sau khi thấy dữ liệu.**
3. Giả thuyết nào không vượt ngưỡng → **báo cáo là bị bác**, không diễn giải lại.
4. `build_corpus.py`, `questions.jsonl`, và cách chấm **không được sửa sau trial đầu
   tiên**. `git status` trên chúng phải sạch trước mỗi lần chấm.
5. Kết quả âm được công bố với cùng độ nổi bật như kết quả dương.

---

## 11. Đầu ra

- `results-d1.md` — nhiễu, bảng theo tầng, phán quyết từng giả thuyết, chi phí thật.
- `data/runs/*.jsonl` — dữ liệu thô, một dòng một câu hỏi, giữ nguyên.
- `run_manifest.json` mỗi run: model, hash mã nguồn, `gate_enabled`, revision ngữ
  liệu, seed, model truy hồi.

**Một câu cho CV, viết trước để tự ràng buộc — nếu số không ra thì câu này không được
dùng:**

> *Đo tỉ lệ deceptive grounding trên 300 câu hỏi pháp luật Việt Nam ở ba mức va chạm
> thực thể lấy từ 18,678 điều luật, rồi hạ nó bằng một cổng kiểm tất định không gọi
> LLM — giả thuyết và ngưỡng đăng ký vào git trước trial đầu tiên.*
