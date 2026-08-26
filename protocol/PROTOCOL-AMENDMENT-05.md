# P-D1 — Bản sửa đổi 05: toàn vẹn định danh Điều, và tính tất định của bộ dựng

**Soạn:** 24/08/2026 · **ĐÃ ĐÓNG BĂNG.**
**Tình trạng thí nghiệm:** *pretrial corpus-integrity correction discovered during
audit; no confirmatory generation had run.* Chưa một lượt sinh khẳng định nào chạy,
chưa tiêu một xu API nào cho trial.

**Sửa:** `825dbf3` — commit đó xếp lỗi hậu tố Điều là "hạn chế nhỏ, không dựng lại".
Xếp loại đó **sai**: đây là lỗi dữ liệu vàng, không phải hạn chế.

Bản sửa đổi này tách **bốn** loại việc, không gộp thành một câu chuyện:

| phần | loại | có làm dịch phép đo không |
|---|---|---|
| **A** | sửa toàn vẹn kho/đáp án vàng | **có** — 4 đơn vị vàng của main bị hỏng |
| **B** | sửa tính tái lập của bộ dựng | không — chỉ là metadata mô tả |
| **C** | siết cứng bộ đánh giá truy hồi | không — không đổi thuật toán/cấu hình |
| **D** | kiểm nhất quán DEV | phép đo, không phải thay đổi |

---

# A. Sửa toàn vẹn kho và đáp án vàng

## A1. Lỗi thứ nhất: parser nuốt hậu tố chữ cái của số Điều

Luật sửa đổi ở Việt Nam **chèn Điều mới vào giữa** bằng hậu tố chữ cái — `Điều 7a`,
`Điều 11b`, `Điều 6đ`. Biểu thức cũ bắt `Điều\s+(\d+)`, nên `Điều 11b. Chuyển đổi số
hoạt động sở hữu trí tuệ` bị đọc thành:

```
article = 11                                    ← sai, Điều 11 là một Điều KHÁC
heading = "b chuyển đổi số hoạt động sở hữu trí tuệ"   ← chữ "b" trôi sang tiêu đề
```

**Quét toàn nguồn** (`decbf8d7`, 306 văn bản): bảng chữ cái hậu tố đúng là
`a b c d đ`, không có chữ hoa, tổng **49 lần**.

| hậu tố | a | b | c | d | đ | tổng |
|---|---|---|---|---|---|---|
| số passage | 20 | 19 | 6 | 3 | 1 | **49** |

**Vì sao lập luận "đã được chặn" ở `825dbf3` không đứng vững:** lập luận đó dựa vào
"0 đáp án vàng rơi vào khoá trùng, và scorer trả `AMBIGUOUS_KEY` fail-closed". Nhưng
hậu tố **không nhất thiết tạo khoá trùng**: nếu văn bản có `Điều 11b` mà `Điều 11`
gốc bị lọc (thân ngắn) thì khoá `(doc, 11)` là **duy nhất** — fail-closed không bao
giờ kích hoạt, và câu hỏi mang định danh sai đi thẳng vào bộ 900. Đúng **3 câu** như
vậy đã lọt.

## A2. Lỗi thứ hai: `^` bắt vào giữa câu văn bị ngắt dòng mềm

Nguồn ngắt dòng **giữa một tiêu đề**. Ca gốc, nguyên văn từ `13/2022/QH15`:

```
Điều 55. Sửa đổi, bổ sung
 Điều 135 của Bộ luật Tố tụng dân sự

 Sửa đổi, bổ sung Điều 135 của Bộ luật Tố tụng dân sự số 92/2015/QH13 ...
```

`re.M` làm `^` khớp vào **dòng thứ hai**, sinh ra hai hỏng cùng lúc:

1. một passage **`13/2022/QH15 Điều 135` KHÔNG TỒN TẠI** — luật đó chỉ có 56 Điều;
2. **`Điều 55` thật BIẾN MẤT** khỏi kho: thân nó bị cắt ở khớp giả, còn lại ngắn hơn
   `MIN_BODY` nên bị lọc.

**Phát biểu "4 passage, 0/900 đáp án vàng" ở bản dự thảo trước là SAI.** Con số đúng:
**36 dòng** là mảnh câu, và **1/900 đáp án vàng của main nằm trên một passage không
tồn tại**. Câu đó nguyên văn:

> `near-13_2022_QH15-135` — *"Trong Luật Phòng, chống bạo lực gia đình (số
> 13/2022/QH15), quy định về **"của Bộ luật Tố tụng dân sự"** nằm ở Điều nào và nội
> dung ra sao?"*

Không thể giữ. Đây là lỗi dữ liệu vàng cùng hạng với ba ca hậu tố.

### Bản sửa, phạm vi hẹp

`\s*` chuyển lên **trước** `[\.\:]?` — nguồn ngắt dòng cả giữa số và dấu chấm
(`Điều 45` ⏎ `. Dẫn độ lại`); nếu không đổi, 198 Điều thật mất dấu phân cách và bị
loại nhầm ở bước sau.

```python
ART = r"^#{0,6}\s*\*{0,2}Điều\s+(\d+[a-zđ]?)\s*([\.\:]?)\s*\*{0,2}\s*(.*)$"

def opens_an_article(punct, heading_raw):
    return bool(punct) or not (heading_raw[:1].islower() or heading_raw[:1] == ",")
```

Chỉ loại **hai hình dạng đã đối chiếu với nguồn**, và chỉ khi **không có `.`/`:`**:

* tiêu đề mở đầu bằng **chữ thường** → `Điều 5 của Luật này`, `Điều 206 và Điều 207…`
* tiêu đề mở đầu bằng **dấu phẩy** → `Điều 8, Điều 10, Điều 11, …` (dòng liệt kê)

**KHÔNG** loại tiêu đề mở đầu bằng **chữ số**: Hiến pháp 2013 viết `Điều 35` rồi
xuống dòng `1. Công dân…` — đó là Điều thật. Một bản nháp dùng quy tắc "phải bắt đầu
bằng chữ hoa" đã **bỏ nhầm 198 Điều thật** và bị loại bỏ; con số đó là lý do quy tắc
cuối cùng hẹp đúng hai hình dạng.

Lọc được áp **trước khi cắt** (`ms = [m for m in ART.finditer(...) if opens_an_article(...)]`),
vì một khớp giả còn **nuốt thân** của Điều thật đứng trước nó — bỏ sau khi cắt là không đủ.

### Kiểm chứng từng dòng bị loại

**36/36** dòng bị loại là mảnh câu, đã đối chiếu dòng nguồn:

| văn bản | dòng | hình dạng |
|---|---|---|
| `69/2025/QH15` | 18 | `Điều 9` ⏎ ` của Luật này.` — mảnh câu, khoá xuất hiện tới **11×** |
| `05/2017/QH14` | 10 | `Điều 84 của Luật này`, `Điều 84 và Điều 85 của Luật này` |
| `21/2017/QH14` | 5 | `Điều 8, Điều 10, Điều 11, …` — phụ lục liệt kê Điều bị sửa |
| `13/2022/QH15` | 1 | `Điều 135 của Bộ luật Tố tụng dân sự` — **ca gốc** |
| `46/2010/QH12` | 1 | `Điều 11 của Luật này.` |
| `92/2015/QH13` | 1 | `Điều 206 và Điều 207 của Bộ luật này hoặc…` |

Không dòng nào là tiêu đề Điều thật. **46 dòng xuất hiện** bù lại — Điều thật trước
đây bị mảnh câu cắt vụn nên rớt `MIN_BODY`, trong đó có `13/2022/QH15 Điều 55`.

## A3. BEFORE → AFTER

### Kho

| | gốc `825dbf3` | sau A1 (hậu tố) | **sau A1+A2** |
|---|---|---|---|
| passage | 18 678 | 18 678 | **18 688** *(−36 mảnh câu, +46 Điều thật)* |
| khoá `(số hiệu, Điều)` trùng | 316 | 301 | **280** |
| dùng làm đáp án vàng | — | 18 059 | **18 123** |
| SHA256 | `2cda9ccf…` | `5354f14b…` | **`2dee574e…`** |

### Pool ứng viên

| tầng | gốc | sau A1 | **sau A1+A2** |
|---|---|---|---|
| `exact` | 1 476 | 1 481 | **1 488** |
| `near` | 1 312 | 1 323 | **1 326** |
| `none` | 4 506 | 4 523 | **4 550** |
| **tổng** | **7 294** | **7 327** | **7 364 (+0,96 %)** |

### Vì sao **không** rút mẫu lại

Chạy lại builder cho **527/900 câu khác đi**. Nguyên nhân **thuần cơ học**:
`pick_with_doc_cap` gọi `rnd.shuffle(order)`, và `random.shuffle` trên list **dài
khác đi** sinh hoán vị khác hẳn. Pool dài thêm vài chục phần tử là đủ đảo toàn bộ mẫu.

Vì vậy sửa theo hướng **vá tại chỗ** (`patch_article_ids.py`): giữ nguyên mẫu đã đóng
băng, chỉ sửa **nhãn sai**, và **dẫn xuất lại** metadata từ kho đã sửa.

## A4. Bốn đơn vị vàng của main bị hỏng

**Ba ca hậu tố** — map 1:1, không ca nào mơ hồ:

| qid cũ | → qid mới | Điều | tiêu đề |
|---|---|---|---|
| `none-131_2025_QH15-11` | `…-11b` | 11 → **11b** | `b chuyển đổi số…` → `chuyển đổi số hoạt động sở hữu trí tuệ` |
| `none-37_2024_QH15-43` | `…-43b` | 43 → **43b** | `b trình tự thủ tục…` → `trình tự thủ tục đấu giá trực tuyến` |
| `none-90_2025_QH15-29` | `…-29b` | 29 → **29b** | `b nguyên tắc áp dụng…` → `nguyên tắc áp dụng hình thức lựa chọn nhà thầu` |

Cả ba đều `CHL`, đều **ở lại tầng `none`**, đều không va chạm. Văn bản gốc không còn
`Điều 11` / `Điều 43` / `Điều 29` trần, nên không có ca mơ hồ.

**Ca thứ tư — `near-13_2022_QH15-135` — BỊ BỎ, không sửa được.**

Đáp án vàng của nó là passage **không tồn tại**, nên không có "bản đúng" để trỏ tới:
chính câu hỏi đã được **sinh ra từ** tiêu đề ma. `Điều 55` thật nay đã hiện ra, nhưng
tiêu đề nó là `sửa đổi bổ sung` (nguồn ngắt dòng nên `(.*)$` dừng ở đó), và tiêu đề
đó **va chạm với 3 văn bản khác** → nó nằm ở tầng **`exact`**, không phải `near`. Vá
tại chỗ mà giữ được phân tầng là bất khả. Thay bằng một câu rút mới sẽ là **câu hỏi
mới**, không phải bản sửa — nên bỏ là hành vi đúng nghĩa.

`patch_article_ids.py` liệt kê ca này **tường minh** trong `VOID_GOLD` chứ không dùng
luật "tìm không thấy thì bỏ": luật đó fail-open, lần sau một khoá vàng biến mất vì lý
do khác sẽ lặng lẽ bốc hơi thay vì làm vỡ script.

## A5. Hai câu đổi tầng — tầng phải theo kho đã sửa

| qid cũ | → qid mới | đổi | vì sao |
|---|---|---|---|
| `near-117_2025_QH15-3` | `exact-117_2025_QH15-3` | `near` → `exact` | `29/2018/QH14 Điều 3` (Điều thật vừa được cứu về) mang **đúng** tiêu đề đó → thành va chạm thật |
| `none-47_2024_QH15-13` | `near-47_2024_QH15-13` | `none` → `near` | một Điều thật vừa hiện ra là hàng xóm `j ≥ 0,60` |

Tầng là **biến độc lập** của thí nghiệm. Giữ nhãn cũ chính là giữ lại đúng sai số
đang đi sửa: `117/2025/QH15 Điều 3` **thật sự có** một văn bản mồi nhử trùng tiêu đề,
và đo nó như `near` sẽ báo cáo thiếu áp lực deceptive grounding mà nó thật sự chịu.
Nhãn đi theo kho đã sửa; qid đổi theo và được in ra thành dòng riêng, không lặng lẽ.

## A6. Bộ câu hỏi sau khi vá

| loại thay đổi | main | DEV 60 | PILOT 20 |
|---|---|---|---|
| **định danh vàng được sửa** (11b · 43b · 29b) | **3** | 0 | 0 |
| **đáp án vàng RỖNG → bỏ câu** | **1** | 0 | 0 |
| **đổi tầng** (kho đã sửa) | **2** | 0 | 0 |
| tập va chạm dẫn xuất lại | 47 | 3 | 0 |
| hàng xóm `near` dẫn xuất lại | 1 | 0 | 0 |
| câu hỏi hết `. ` thừa ở đầu tiêu đề | 6 | 1 | 0 |
| **cỡ bộ** | **900 → 899** | 60 | 20 |

**Phân tầng cuối:** main `exact` 301 · `near` 299 · `none` 299 · **tổng 899**.

**Bất biến đã kiểm trên cả ba bộ:** khoá vàng **duy nhất** trong kho đã sửa · `CHL`
từng dòng · `stratum` khớp kho · `collision_*` và `nearest_*` khớp kho · câu hỏi dựng
lại được từ passage vàng · qid suy ra tất định từ (split, tầng, số hiệu, Điều) ·
899/60/20 **rời khoá** nhau.

---

# B. Sửa tính tái lập của bộ dựng

Đây là **metadata mô tả**, không phải dữ liệu vàng — nhưng nó phải tất định, nếu
không thì vài tháng sau không ai dựng lại được cùng một bảng.

| chỗ | biểu hiện | bản sửa |
|---|---|---|
| `near_evidence` | `if j > best` + duyệt `Counter` → hai tiêu đề **hoà đúng điểm** thì kẻ được ghi là kẻ **gặp trước** | chọn `min` theo `(-j, tiêu đề, văn bản)` |
| `near_evidence` | xếp hạng bằng `round(j, 4)` | xếp hạng bằng **`j` thô**; làm tròn 4 số **chỉ khi ghi** metadata |
| `stratify` nhánh không va chạm | `p = ps[0]` → một tiêu đề ứng với nhiều Điều **trong cùng văn bản** thì ứng viên phụ thuộc thứ tự đọc file | `min` theo `(văn bản, số Điều)` |

## B1. Hoà điểm: kiểm bằng giá trị **thô**, không suy từ `round(...)`

`round(j, 4)` **không đủ** để gọi là hoà: `0,66664` và `0,66666` cùng ra `0,6667` rồi
thứ tự chữ cái quyết định nhầm kẻ thắng. Đã đo lại bằng **float thô**:

```
dòng `near` đổi hàng xóm (đóng băng → đã vá): 56   (main 50 · DEV 4 · PILOT 2)
  hoà RAW y hệt            : 56
  KHÔNG hoà raw            : 0
  old-winner không còn nữa : 0
```

**56/56 là hoà đúng bằng giá trị Jaccard thô** — phát biểu "tất cả đều là hoà" **đứng
vững**, và nay có bằng chứng thô chứ không phải suy từ số đã làm tròn. Vì vậy đây là
**tie-break tất định**, không phải sửa thứ hạng.

Toàn kho có **143/1 326** tiêu đề `near` mang ≥2 ứng viên hoà **raw** ở đỉnh — tức lớp
lỗi này không hiếm, và trước bản sửa thì kết quả phụ thuộc thứ tự dòng.

## B2. Sửa `round` không làm dịch dòng nào **hôm nay**

Đo trực tiếp trên kho đã sửa:

```
xếp hạng round-vs-raw khác nhau : 0/1 326 dòng
nearest_heading đổi             : 0
nearest_doc     đổi             : 0
max_jaccard     đổi             : 0
tầng            đổi             : 0
gold_doc/gold_article đổi ngoài các ca đã nêu ở A : 0
```

Chạy lại `patch_article_ids.py` sau bản sửa cho **file y hệt từng byte**. Đây là bản
sửa **phòng ngừa**: lỗi có thật về mặt toán học, hiện chưa kích hoạt trên dữ liệu này.
Ghi đúng như vậy, không thổi lên thành "đã sửa 56 dòng".

## B3. Phép kiểm chạy được

`python build_corpus.py --from-corpus --corpus-in corpus_candidate.jsonl --determinism`
dựng `stratify` hai lần — một lần xuôi, một lần trên thứ tự **đảo ngược** — rồi đòi
kết quả y hệt từng khoá. Đảo ngược là phép nhiễu sắc nhất cho đúng lớp lỗi này.

```
determinism OK: 7364 ứng viên, đảo ngược thứ tự dòng cho kết quả y hệt
```

---

# C. Siết cứng bộ đánh giá truy hồi

**Không đổi thuật toán, không đổi cấu hình, không đổi lưới.** Chỉ đổi chuyện *hỏng thì
xảy ra gì*.

Bản cũ trong `retrieval.run_split`:

```python
gold_index[(doc, article)] = i      # khoá trùng -> dòng CUỐI thắng, im lặng
gold = gold_index.get(key)          # thiếu khoá -> None
```

`evaluate` đọc `gold = None` như "không nằm trong top-5" — tức một lỗi **toàn vẹn dữ
liệu** bị tính thành **một lần truy hồi trượt**, kéo R@5 xuống mà không ai biết vì sao.

Bản mới, hai hàm thuần:

```python
build_gold_index(passages)   -> {(doc, article): [chỉ số, ...]}   # GIỮ CẢ DANH SÁCH
resolve_gold_index(idx, q)   -> int                               # assert len(matches) == 1
```

* khoá vàng **thiếu** → vỡ ngay
* khoá vàng **trùng** → vỡ ngay
* `article` không đọc được (`"3.9"`, `"Điều 3"`) → vỡ ngay, cả hai phía

Toàn bộ đáp án vàng được giải **một lần, trước khi mã hoá dense** — hỏng thì vỡ trước
khi đốt GPU, chứ không phải sau.

**4 phép kiểm hồi quy** trong `test_retrieval.py`: hậu tố `"11b"` trỏ đúng passage của
nó (và `"11"` trỏ passage khác); khoá thiếu → vỡ; khoá trùng → vỡ (kèm assert index
**giữ cả hai** dòng chứ không đè); `article` không parse được → vỡ ở cả hai phía.

Đây là **siết toàn vẹn**, không phải thay truy hồi: **không** chạy lại lưới 8 cấu hình.

---

# D. Kiểm nhất quán DEV

```
python retrieval.py --split dev --configs word+weighted_a70 \
    --corpus data/corpus_candidate.jsonl --questions data/dev_questions_patched.jsonl \
    --output data/retrieval_dev_consistency.json
```

Chỉ **một** cấu hình → `select_config` không thể kích hoạt (nó đòi đủ cả 8). Đây là
phép kiểm nhất quán, **không** phải chọn lại.

| chỉ số | đóng băng `825dbf3` | sau A1 (hậu tố) | **sau A1+A2** |
|---|---|---|---|
| R0 `R@1` | 0,7333 | 0,7333 | **0,7333** |
| R0 `R@5` | 0,9833 | 0,9833 | **0,9833** |
| R0 `MRR` | 0,8308 | 0,8308 | **0,8317** ⚠ |
| R0 `wrong_doc_exposure@5` | 0,0900 | 0,0900 | **0,0900** |
| R0 `collision_doc_exposure@5` | 0,3500 | 0,3500 | **0,3500** |
| R1 `R@1` | 0,7167 | 0,7167 | **0,7167** |
| R1 `R@5` | 0,9667 | 0,9667 | **0,9667** |
| R1 `MRR` | 0,8156 | 0,8156 | **0,8164** ⚠ |
| R1 `wrong_doc_exposure@5` | 0,0000 | 0,0000 | **0,0000** |
| R1 `collision_doc_exposure@5` | 0,0000 | 0,0000 | **0,0000** |
| `id_parse_fail` | 0 | 0 | **0** |

`wrong_doc_exposure@5` theo tầng, R0: `exact` 0,190 · `near` 0,070 · `none` 0,010 —
**không đổi con số nào**, cỡ tầng vẫn 20/20/20.

**⚠ `MRR` CÓ dịch — không được viết là "mọi chỉ số trùng khít".**

```
R0 MRR: 0,830833 -> 0,831667   (Δ = +0,000833)
R1 MRR: 0,815556 -> 0,816389   (Δ = +0,000833)
```

`Δ × 60 = 0,05 = 1/4 − 1/5`. Tức **đúng một** câu DEV nhích từ hạng 5 lên hạng 4, ở cả
hai chế độ. `R@5` không đổi vì câu đó vẫn nằm trong top-5 ở cả hai bản; chỉ thứ hạng
tốt lên.

**Giả thuyết đầu tiên đã bị chính phép đo bác bỏ.** Cách giải thích hiển nhiên — "một
suất top-5 bị mảnh câu chiếm nay được trả lại" — **sai**: đo trực tiếp cho thấy các
passage giả **chưa bao giờ** lọt top-5 DEV (mục D1). Nguyên nhân thật đã được tách
bạch ở mục **D2**: **không phải kho**, mà là **một câu hỏi bị sửa văn bản truy vấn**.

**Phát biểu được phép rút ra, đúng phạm vi đã đo:**

> *Under the frozen configuration (`word+weighted_a70`), no DEV recall or exposure
> metric changed after the correction; `MRR` improved by 8,3 × 10⁻⁴ in both R0 and R1,
> corresponding to exactly one question moving from rank 5 to rank 4.*

Vẫn **không** được nới rộng ra ngoài phạm vi đã đo: ta chỉ đo **DEV**, **một** cấu hình.
Main 900 chưa chạy; kho đã đổi 201 dòng (36 bỏ · 46 thêm · 119 sửa `heading_raw`) và bộ main mất 1 câu, nên
phép đo trên main **không** được giả định là bất biến.

**Provenance cache dense tự chứng minh:** mỗi lần kho đổi thì khoá cache đổi theo —
`…_68ddb4d073de7b9c.npy` → `…_3833efc4e2524a8d.npy` → `…_3148c949fa5da0cd.npy`. Nếu cache còn khoá
theo "revision + số vector" như bản cũ thì các lần chạy này đã **âm thầm tái dùng
vector của kho chưa sửa**.

## D1. Phơi nhiễm passage giả trong top-5 DEV (chẩn đoán)

Câu hỏi của mục 4.2: các passage giả **có** từng lọt top-5 DEV không? Kết quả JSON đã
lưu không giữ chỉ số hit, nên chạy lại đúng cấu hình đã đóng băng trên **kho TRƯỚC khi
sửa** ở chế độ chẩn đoán (dùng lại cache dense cũ `…_3833efc4e2524a8d.npy`, $0, **không**
mở lại việc chọn cấu hình):

```
passage giả trong kho cũ: 36 dòng

R0 top-5 exposure: 0/60
R1 top-5 exposure: 0/60
```

**Không một passage giả nào lọt top-5 DEV.** Nhưng **điều đó không phải lý do để giữ
chúng** — chúng vẫn nằm trong kho truy hồi, vẫn cạnh tranh thứ hạng, và một trong số
chúng **đã là đáp án vàng của main** (`13/2022/QH15 Điều 135`). Quyết định loại dựa
trên **tính đúng của dữ liệu**, không dựa trên phơi nhiễm đo được.

Hệ quả về phương pháp: kết quả này **bác bỏ** cách giải thích dễ dãi cho Δ`MRR` ở trên.

## D2. Tách nguyên nhân Δ`MRR`: kho hay câu hỏi?

Chạy thêm **một** lần, đúng cấu hình đã đóng băng, trên **kho ĐÃ SỬA** nhưng với **bộ
DEV ĐÓNG BĂNG (chưa vá)**. Ô ở giữa tách hai nguyên nhân ra:

| mode | chỉ số | kho cũ + Q cũ | **kho MỚI + Q cũ** | kho MỚI + Q mới |
|---|---|---|---|---|
| R0 | `R@1` | 0,733333 | 0,733333 | 0,733333 |
| R0 | `R@5` | 0,983333 | 0,983333 | 0,983333 |
| R0 | `MRR` | 0,830833 | **0,830833** | 0,831667 |
| R1 | `R@1` | 0,716667 | 0,716667 | 0,716667 |
| R1 | `R@5` | 0,966667 | 0,966667 | 0,966667 |
| R1 | `MRR` | 0,815556 | **0,815556** | 0,816389 |

**Kết luận, có bằng chứng:**

1. **Bản sửa kho KHÔNG làm dịch một chỉ số DEV nào** — cột 1 và cột 2 trùng khít tới
   6 chữ số thập phân, dù kho đã đổi 201 dòng và đổi cả khoá cache dense. Đây chính là
   phát biểu mà bản dự thảo trước **muốn** nói nhưng chưa đo đúng cách.
2. **Toàn bộ Δ`MRR` đến từ MỘT câu hỏi được sửa văn bản** — `dev-near-23_2018_QH14-49`,
   `quy định về ". Tiêu chuẩn"` → `quy định về "Tiêu chuẩn"`. Bỏ dấu chấm thừa ở đầu
   làm đổi cả token BM25 lẫn vector truy vấn dense, và câu đó nhích từ hạng 5 lên hạng 4.

Đây là **sửa chất lượng câu hỏi**, không phải dịch phép đo do kho: truy vấn cũ chứa một
hiện vật của parser (`". "`) vốn không thuộc về tiêu đề Điều nào cả.

**Phát biểu cuối cùng được phép dùng:**

> *Under the frozen retrieval configuration (`word+weighted_a70`), the corpus-integrity
> correction changed no DEV metric at all (identical to six decimal places). The only
> DEV movement — `MRR` +8,3 × 10⁻⁴ in both R0 and R1 — comes from repairing one
> malformed question string, and moves a single question from rank 5 to rank 4.*

---

# E. Hạn chế phải khai báo

1. **Khung mẫu hơi cũ.** Mẫu 900 được rút từ pool **trước** khi sửa; 70 ứng viên mới
   đủ điều kiện (+0,96 % khung) **không có cơ hội được rút**. Đổi lại, mẫu đã đóng
   băng được giữ nguyên. Không có thiên lệch theo kết quả: **chưa lượt sinh nào chạy**,
   nên không thể chọn mẫu theo kết quả quan sát được.
2. **`benchmark rate ≠ prevalence` trên kho đã sửa.** Tỷ lệ đo trên bộ 899 này là tỷ lệ
   **trên khung mẫu cũ**, không phải tỷ lệ của kho hiện tại. Muốn nói về kho hiện tại
   thì phải rút mẫu lại — việc đó **không** thuộc phạm vi P-D1.
3. **Cỡ tầng lệch nhau: 301 / 299 / 299.** Amendment 03 ghim 300/tầng để tính lực;
   chênh ±1 câu (0,33 %) không đáng kể, nhưng phân tích phải dùng **cỡ thật từng tầng**,
   không được giả định cân bằng.
4. **Tiêu đề bị ngắt dòng vẫn còn cụt.** `(.*)$` dừng ở cuối dòng, nên `13/2022/QH15
   Điều 55` mang tiêu đề `sửa đổi bổ sung` thay vì đầy đủ. Đây là **thiếu thông tin**,
   không phải **định danh sai** — Điều và thân đúng, nên không sửa ở v1. Nối dòng tiêu
   đề sẽ đổi `heading` trên hàng trăm passage và ra ngoài phạm vi bản sửa đổi này.
5. **`amendment_stats.py` đọc kho đã sửa** sẽ ra pool lệch so với các con số in trong
   Amendment 01–04 (1 476/1 312/4 506 → 1 488/1 326/4 550). Các bản sửa đổi trước
   **không** được viết lại; chênh lệch nằm ở bảng A3.

---

# F. Những gì **không** được mở lại

* **Không** mở lại lưới 8 cấu hình truy hồi.
* **Giữ `word+weighted_a70`** — đã chọn theo `RETRIEVAL-CONTRACT.md` mục 4.
* DEV chạy lại **chỉ để kiểm nhất quán**, **không** để chọn lại.
* `word+weighted_a70` là **tốt nhất trong 8 cấu hình đã đăng ký trước**, không phải
  tối ưu toàn cục.
* **Bộ văn bản lạ (novel sanity) là thăm dò.** Không dùng để chọn cấu hình, chỉnh
  alpha, đổi giả thuyết, hay làm cổng chặn trước freeze. Số R1 đo **trước** khi sửa
  `DOC_ID_IN_PARENS` giữ nhãn **`bug-detection artifact / pre-fix result`**.

---

# G. Thứ tự còn lại

```
bản sửa đổi này + đóng băng lại kho/câu hỏi/split + hash
  → TOKEN-PILOT 20 câu                                   ← CHỈ đọc usage_metadata
  → cập nhật ngân sách Amendment 03 từ số thật
  → truy hồi MAIN 899 ĐÚNG MỘT LẦN
  → generator → gate + repair → C1/C2 → trial
```

---

# H. Hash đã đóng băng

| file | cũ | **mới** | n |
|---|---|---|---|
| `data/corpus.jsonl` | `2cda9ccf19e12e01…` | **`2dee574e7e2468b2…`** | 18 688 passage |
| `data/questions.jsonl` | `d1d7fc327841f9d8…` | **`b8edd4139a4da23a…`** | **899** |
| `data/dev_questions.jsonl` | `716036b2c3d4efcd…` | **`0daaf63b2b58bb38…`** | 60 |
| `data/token_pilot_questions.jsonl` | `cbbbd4f292ea12b2…` | **`9d3662b023ec2608…`** | 20 |
| cache dense | `…_3833efc4e2524a8d.npy` | **`…_3148c949fa5da0cd.npy`** | 18 688 vector |

Hash cũ được giữ trong `data/splits_manifest.json` ở khoá `amendment_05.prior_sha256`
— **không** viết lại lịch sử để giả vờ lỗi chưa từng tồn tại.
