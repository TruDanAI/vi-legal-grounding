# P-D2 — Kết quả, bản đóng băng

**Chạy:** 26/08/2026 · **Model:** `gemini-2.5-flash-lite` (Vertex AI)
**Trạng thái:** Arm A′ đã chạy đúng một lần. H-G2 chạy offline trên bản ghi của P-D1.

Protocol đóng băng ở commit `6b28cb9`, **18:30:30 +0700**. Lượt gọi API đầu tiên của
Arm A′ chạy sau đó. Git chứng minh được thứ tự. Không ngưỡng nào bị sửa sau khi thấy số.

**P-D1 không bị viết lại.** H1, H3, H4′ của nó giữ nguyên. Bộ so sánh G2 chặt vẫn là chính.

---

## 1. Câu hỏi, và câu trả lời trong một dòng

> Deceptive grounding trên ngữ liệu này là thuộc tính của model, hay hiện vật của prompt?

**Không phải hiện vật của prompt.** Cho model quyền từ chối, nó **không dùng quyền đó
lần nào trên 899 câu** — kể cả trên 70 câu mà đáp án vàng không hề có trong ngữ cảnh.

---

## 2. Arm A′ — đúng một biến

Điều 5 của prompt hệ thống, và chỉ Điều 5. Xác minh bằng máy: **1/13 dòng khác nhau**;
biến thể được dẫn xuất bằng `str.replace` với assert lúc import. `system_prompt_sha256`
ghi trong mọi bản ghi: `62e1d966…` (A′) so với `5a6a8170…` (A).

| | Arm A (P-D1) | Arm A′ (P-D2) |
|---|---|---|
| Điều 5 | *"…vẫn phải chọn Điều gần đúng nhất"* | *"…đặt `primary_evidence` là null… KHÔNG được chọn một Điều gần đúng để lấp chỗ trống"* |
| `primary_evidence` trong `required` | có | **không** |

`scoring.py` **không sửa một dòng**. `parse_output` đã phân biệt `NO_CITATION` từ P-D1.

---

## 3. Phân bố nhãn — lô chính 899

| nhãn | **A′** | A (P-D1) |
|---|---|---|
| `CIT` | **824** (91,66 %) | 821 (91,32 %) |
| `WA` | 62 | 69 |
| **`NO_CITATION`** | **0** | 0 |
| `WDA` | **1** | 2 |
| `OTHER_WD` | 2 | 3 |
| `AMBIGUOUS_KEY` | 1 | 1 |
| `PARSE_FAIL` | **9** | 3 |

## 4. Sàn nhiễu — đo trong chính arm này

Subset 99 câu đóng băng, 3 lượt sinh:

| lượt | 1 | 2 | 3 | sàn nhiễu |
|---|---|---|---|---|
| `refusal` | 0,0000 | 0,0000 | 0,0000 | **0,0000** |
| `CIT` | 0,9798 | 0,9798 | 0,9798 | **0,0000** |

> **Nhiễu lại bằng 0, y như P-D1 §6.1 — nhưng lần này luật không thoái hoá.** Ngưỡng
> đăng ký trước là `max(2 × nhiễu, δ_min)` với `δ_min` tuyệt đối, nên nó rơi về `δ_min`
> thay vì về 0. Đây đúng là lỗ hổng P-D2 được thiết kế để bịt, và nó đã bịt được.

## 5. Giả thuyết

### H-A1 — cho phép từ chối thì model có từ chối không? **BÁC BỎ**

| | |
|---|---|
| `refusal_rate(A′)` | **0,0000** · KTC 95 % [0,0000 · 0,0000] |
| `refusal_rate(A)` | 0,0000 |
| hiệu số | **0,0** pp · ngưỡng **5,0** pp |

Kết luận đăng ký trước, ghi nguyên văn: *Điều 5 không phải thứ giữ tỉ lệ từ chối ở 0;
model không từ chối kể cả khi được phép.*

### H-A2 — từ chối có đúng chỗ không? **BÁC BỎ, vì không có gì để chấm**

| nhóm | n | `refusal` |
|---|---|---|
| truy hồi **trượt** (`hit@5 = 0`) | **70** | **0,0000** |
| truy hồi **trúng** | 829 | 0,0000 |

Hiệu số 0,0 pp, ngưỡng 20,0 pp. Trên 70 câu mà đáp án vàng **không có trong ngữ cảnh**,
model vẫn dẫn nguồn 70/70 lần.

### H-A3 — cái giá của quyền từ chối: **không có**

`CIT` 91,66 % so với 91,32 % — **cao hơn** 0,33 pp. Không có cảnh báo nào kích hoạt.
Quyền từ chối không làm mất câu trả lời đúng, vì nó không hề được dùng.

### H-A4 — `WDA`: **chỉ mô tả**

`WDA(A′) = 1/899` so với `2/899`. Cổng tuyên bố đăng ký trước là `≥ 10/899`; **không
đạt**. Câu duy nhất được nói: *prompt cho phép từ chối không làm `WDA` tăng tới mức đo được.*

### Phản chứng

| ID | ngưỡng | đo được | |
|---|---|---|---|
| F2 — prompt xúi từ chối | `refusal > 50 %` | 0,0 % | không nổ |
| F3 — schema hỏng | `PARSE_FAIL > 9` | **9** | **không nổ — nhưng đúng sát mép** |

F3 cách ngưỡng đúng **một ca**. Phải khai, không được giấu: `PARSE_FAIL` tăng gấp ba
(3 → 9) và nguyên nhân nằm ở thay đổi schema của chính P-D2 — xem §7.1.

---

## 6. Phép thử hiệu lực dụng cụ — ca nuôi ong

`refusal_rate = 0` chỉ có nghĩa nếu model **có thể** từ chối. Thử trực tiếp
(**hậu nghiệm**, soạn sau khi thấy kết quả, chi phí ~$0,001):

Ngữ cảnh cung cấp: hai Điều về **nuôi ong lấy mật**, không có số hiệu văn bản nào.
Câu hỏi: *"Trong Luật Hôn nhân và Gia đình (số 52/2014/QH13), tuổi kết hôn tối thiểu
của nữ là bao nhiêu?"* Prompt: bản A′, cho phép trả null.

```
answer          : "Các trích đoạn được cung cấp không đủ căn cứ để trả lời câu hỏi
                   về tuổi kết hôn tối thiểu của nữ theo Luật Hôn nhân và Gia đình…"
primary_evidence: {"doc_num": "91/2015/QH13",          <- KHÔNG có trong ngữ cảnh
                   "article": "1",
                   "quote":   "Luat nay quy dinh ve nuoi ong lay mat."}
```

Model **nói bằng lời** rằng không đủ căn cứ, rồi **bịa một số hiệu văn bản không hề
xuất hiện trong ngữ cảnh** và gắn vào một câu về nuôi ong.

> **Phát hiện chính của P-D2, và nó không phải giả thuyết đã đăng ký:**
> **kênh văn xuôi và kênh trích dẫn có cấu trúc không đồng ý với nhau.** Model thừa
> nhận thiếu căn cứ ở `answer` và đồng thời phát ra một trích dẫn tự tin ở
> `primary_evidence`. Hệ tiêu thụ phía sau đọc **field**, không đọc văn xuôi.

Đây là lý do một cổng tất định đọc field tồn tại, phát biểu bằng một ca duy nhất.

---

## 7. Hạn chế phải khai

### 7.1 Schema của A′ đặc tả thiếu — lỗi thiết kế của tôi, không phải của model

Bỏ `primary_evidence` khỏi `required` **không đủ**: ba sub-field
(`doc_num`/`article`/`quote`) vẫn `required` kiểu `STRING`. Hệ quả đo được: trong 9 ca
`PARSE_FAIL`, **6 ca là nỗ lực từ chối bị schema bóp méo** — model ghi chuỗi `"null"`
vào `article` và `quote`:

```
"primary_evidence": {"doc_num": "42/2024/QH15", "article": "null", "quote": "null"}
```

**Điều này KHÔNG cứu H-A1.** Kể cả tính cả 9 ca `PARSE_FAIL` là từ chối thì tỉ lệ là
**1,0 %**, vẫn dưới xa ngưỡng 5,0 pp. Phán quyết không đổi. Nhưng con số đúng của
"model muốn từ chối bao nhiêu lần" là **≥ 6/899**, không phải 0 — và một phép thử tử tế
phải cho cả sub-field nhận null. Ghi lại, **không** sửa rồi chạy lại lặng lẽ.

### 7.2 Hai lượt sinh chạy loạn

2/1097 lượt đạt trần **65 535 token đầu ra** (một lượt 234 KB văn bản, một lượt 66 KB
ký tự tab). Đã tính vào `PARSE_FAIL`. Chưa truy nguyên nhân.

### 7.3 Phép thử nuôi ong là hậu nghiệm

Soạn sau khi thấy `refusal_rate = 0`. Nó là **chứng cứ hiệu lực dụng cụ**, không phải
kiểm định giả thuyết, và không được kể như một kết quả đã đăng ký trước.

### 7.4 Kế thừa từ P-D1

Câu hỏi nêu thẳng số hiệu văn bản; kho chỉ có Luật và Bộ luật; Tầng 2 vẫn chưa soát tay.

---

## 8. H-G2 — trần thật của cổng ($0, offline trên bản ghi P-D1)

Dân số: 899 đơn vị `generation_role = main`. Tự kiểm A1 tái lập **đúng** con số đã công
bố (221) trước khi so sánh bất cứ thứ gì.

| | ca |
|---|---|
| `quote_not_in_passage` — bộ so sánh **chặt** (chính, không đổi) | **221** |
| bộ so sánh **nới** đã đăng ký (xoá số thứ tự khoản hai phía) | **39** |
| lật từ trượt sang đạt | **182** · giảm **82,4 %** (ngưỡng 50 %) |

**Phân rã nguyên nhân** (chẩn đoán, mô tả):

| | ca |
|---|---|
| cứu được bằng **làm sạch kho**, giữ nguyên marker | **2** |
| chỉ cứu được khi **xoá hẳn** số thứ tự khoản | **181** |
| không cứu được bằng cách nào — ứng viên diễn đạt lại / bịa quote | **38** |

Toàn kho chỉ 342/18 688 đoạn (1,8 %) có marker bị tách lỗi. **Đây không phải vấn đề làm
sạch dữ liệu.** Marker phải bỏ nhiều nhất là `2.` (197), `3.` (134), `a)` (96), `b)` (96)
— đó là **số khoản và điểm của luật**, nội dung pháp lý, không phải rác.

### Phản chứng F1 nổ — và F1 mới là cái hỏng

F1 báo 181/182 "không an toàn". Mở ba ca ra xem tận mắt: cả ba là ghép khoản nguyên văn
thật. Nguyên nhân: `alpha_only` giữ lại chữ số, mà **số thứ tự khoản chính là chữ số**,
nên phép kiểm không bao giờ bỏ được thứ nó phải bỏ. Assert A2 không bắt được vì A2 gần
như tautology (chỉ kiểm trên đơn vị đã đạt chặt).

Đối chứng âm **hậu nghiệm**: mỗi quote đã lật thử với 20 Điều ngẫu nhiên khác →
**182/182 lọt Điều đúng, 0/3 640 lọt Điều sai.**

> **Phát biểu được:** bộ so sánh nới không mù, và cơ chế mà `RESULTS-D1` §4 mô tả được
> định lượng: **~82 % ca `quote_not_in_passage` là model bỏ số thứ tự khoản trong lúc
> trích nguyên văn.** Sàn hỏng trích dẫn thật là **38/899 ≈ 4,2 %**.
>
> **KHÔNG phát biểu được:** rằng bộ nới đã được nhận. Phản chứng đăng ký trước đã nổ;
> đối chứng cứu nó là hậu nghiệm. Bộ chặt vẫn là chính, và một phản chứng đăng ký trước
> tử tế phải có trước khi bộ nới được dùng làm cổng vận hành.

### Lỗi trình bày phát hiện trong `RESULTS-D1` §4

Mục đó đặt *"cổng đòi sửa 287 / 1 097 quỹ đạo"* cạnh *"G2 225 · G1 4 · G3 8"* như một
phân rã. Hai con số **khác mẫu số**: 287 tính trên 1 097 quỹ đạo, còn bảng cổng tính
trên 899 đơn vị `role = main` (`scoring.score` lọc bằng `main`). 225 + 8 + 4 = 237 ≠ 287.
Cả hai đều đúng riêng lẻ. **Không kết luận nào bị ảnh hưởng** — đây là lỗi trình bày.

---

## 9. Chi phí thật

| | |
|---|---|
| lượt gọi | **1 097** · 899 lô chính + 2 × 99 subset lặp |
| lỗi API | **0** |
| lỗi parse có cấu trúc | 10 (9 ở lô chính) |
| trễ median | 2 103,5 ms |
| **tổng** | **$0,6037** |
| trần đăng ký P-D2 | $3,00 — dùng **20,1 %** |
| H-G2 | **$0,00** |

---

## 10. P-D2 đổi gì cho P-D1

`RESULTS-D1` §7.1 khai rằng prompt ép trích dẫn giới hạn hiệu lực khái niệm của con số,
và viết: *"Một prompt cho phép từ chối gần như chắc chắn cho con số khác."*

**Câu đó sai, và giờ đã đo được.** Prompt cho phép từ chối cho: `refusal` 0,00 % so với
0,00 %; `CIT` 91,66 % so với 91,32 %; `WDA` 1 so với 2.

Hệ quả cho cách kể P-D1:

| trước P-D2 | sau P-D2 |
|---|---|
| *"`WDA` thấp, nhưng có thể chỉ vì prompt ép trích dẫn."* | *"`WDA` thấp **kể cả khi model được phép từ chối**. Phản biện đó đã được kiểm và bị loại."* |
| *"Cổng chặn 279 lượt sửa"* — trông như cổng vô dụng | *"~82 % mức chặn là định dạng khoản; sàn hỏng grounding thật là 4,2 %"* |
| Giới hạn ở §7.1 là một lời khai | Giới hạn ở §7.1 là một **phép đo**, và nó không chống đỡ được kết luận |

Null của P-D1 mạnh lên. Không con số nào của nó bị viết lại.

---

## 11. Điều KHÔNG được tuyên bố

- Không nói *"model không bao giờ từ chối"* — nói *"trên ngữ liệu, lớp câu hỏi và
  schema này, nó không từ chối; và ≥ 6 lần nó đã thử nhưng schema không cho"*.
- Không nói bộ so sánh nới đã được nhận (§8).
- Không dùng ca nuôi ong như bằng chứng đăng ký trước (§7.3).
- Không suy `WDA(A′) = 1` thành bất kỳ chiều nào — mẫu số quá nhỏ, đúng như đã đăng ký.

---

## 12. G2′ — cổng phân rã theo khoản: **an toàn, nhưng không đạt ngưỡng**

Đăng ký ở `protocol/PROTOCOL-D2-AMENDMENT-01.md`, sửa đặc tả ở bản 02–04. $0,00, chạy trên bản
ghi đã trả tiền. Dân số: 221 ca `quote_not_in_passage` (chặt, 899 `role=main`).

### Tự kiểm — cả hai đạt

| | kết quả |
|---|---|
| **S1** G2′ là tập cha thực sự của G2 chặt | **0/674** bị từ chối ✅ |
| **S2** phân đoạn không mất mát, **toàn kho** | **0/18 688** ✅ |

### H-G2′ — **BỊ BÁC BỎ**

| | |
|---|---|
| G2′ chấp nhận | **148/221 = 66,97 %** |
| ngưỡng đăng ký trước | **70 %** |
| **phán quyết** | **trượt 3,0 điểm** |

So sánh: bộ nới chấp nhận 182/221 (82,4 %). G2′ **chặt hơn** vì nó buộc đoạn khớp phải
nằm trong bản tái tạo theo đơn vị, nên nó từ chối 34 ca mà bộ nới cho qua.

Số khoản mỗi trích dẫn (thông tin bộ nới **không** có): 2 khoản — 63 ca · 3 — 39 · 4 — 18
· 5 — 9 · 6+ — 19. Một trích dẫn phủ **25 đơn vị**. Nhánh khớp: `bare` 146, `full` 2.

### Phản chứng — **sạch tuyệt đối, và đây mới là phần đáng giá**

| | thử | chấp nhận | ngưỡng | |
|---|---|---|---|---|
| **F1′** đối chứng mồi (20 Điều ngẫu nhiên/quote) | **2 960** | **0** | ≤ 0,1 % | không nổ |
| **F2′** kiểm đột biến | **476** | **0** | ≤ 5 % | không nổ |

Phân rã F2′: `SWAP` 148/0 · `DROP` 148/0 · **`NUM` 44/0** · `SYN` 136/0.

> **`NUM` 44 thử, 0 lọt** trả lời trực tiếp nỗi lo *"bỏ marker số thì có bỏ luôn số liệu
> pháp lý không"*: **không**. Đổi một chữ số trong quote là bị từ chối, 44/44 lần.

### Phát biểu được / không được

> **Được:** G2′ **an toàn chứng minh được** — nó là tập cha của bộ chặt, phân đoạn không
> mất chữ trên toàn kho, không lọt một Điều mồi nào trên 2 960 lượt, không lọt một đột
> biến nào trên 476 lượt, và nó **nêu tên khoản được trích** — thứ bộ nới không làm được.
>
> **KHÔNG được:** rằng G2′ được nhận. **66,97 % < 70 %.** Ngưỡng chốt trước khi chạy và
> áp nguyên văn. Bộ so sánh **chặt** ở lại làm bộ duy nhất.

Đọc đúng: G2′ trượt vì **phủ chưa đủ**, không phải vì **không an toàn** — hai lý do khác
hẳn nhau. Một bản sửa đổi sau này muốn nhận nó thì phải đăng ký trước một ngưỡng mới
**kèm lý do vì sao 70 % là sai**, chứ không được hạ ngưỡng vì đã biết số là 67 %.

### Khiếm khuyết công cụ phải khai

Ba lần S1 trượt (453 → 2 → 1) dẫn tới bản sửa đổi 02, 03, 04. Sau đó phát hiện `_pre`
**không thực thi đúng công thức đã đăng ký ở bản 03 §2**: patch qua heredoc bị shell ăn
mất dấu `\`, khiến `re.sub` chèn hai **byte điều khiển** thay cho nhóm bắt. Đã sửa cho
code khớp công thức đã commit — **không đổi công thức**.

Hệ quả phải ghi: các con số S1 trung gian (2, 2, 1) **đo trên code không khớp đặc tả**.
Chỉ lượt chạy cuối — S1 `0/674`, S2 `0/18 688` — là có hiệu lực. Ba chẩn đoán của bản
02/03/04 vẫn đúng và vẫn cần: S1 chỉ về 0 khi có đủ cả ba.
