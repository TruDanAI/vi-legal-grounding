# P-D1 — Hợp đồng truy hồi (đóng băng TRƯỚC khi chạy DEV)

**Soạn:** 23/08/2026 · **Chưa chạy cấu hình nào trên DEV.** · Commit file này trước.

Mục đích: cố định **cách đo** và **cách chọn** trước khi nhìn bất kỳ con số nào. Không
có file này thì việc "thử thêm một cấu hình nữa" sau khi thấy kết quả xấu là không phân
biệt được với nghiên cứu.

---

## 1. Hai chế độ

### R0 — truy hồi lai toàn kho

| | |
|---|---|
| kho | **toàn bộ 18.678 passage** |
| truy vấn | **nguyên văn câu hỏi**, không tiền xử lý riêng |
| trường được đánh chỉ mục | `doc_num` + `doc_title` + `heading` + `text` |
| lọc theo metadata | **KHÔNG** |
| top-k | **5** |

**Cấm** dùng `gold_doc` / `gold_article` từ metadata câu hỏi làm đầu vào. Chỉ được dùng
đúng những gì người dùng thực sự gõ ra — tức chuỗi `question`.

### R1 — ablation nhận biết định danh, **chỉ ở tầng truy hồi**

```
parse số hiệu từ CHÍNH câu hỏi   (regex \d+/\d{4}/[A-ZĐ]+\d*)
  → khớp được  : giới hạn truy hồi trong văn bản đó, lấy top-5 trong đó
  → không khớp : rơi về R0 và ghi `id_parse_fail`
```

Đã đo trước: regex khớp **304/305** số hiệu trong kho và parse đúng **899/900** câu hỏi
chính. Ca trượt duy nhất là `Hiến pháp 2013` — không mang số hiệu. Vậy `id_parse_fail`
kỳ vọng ≈ 1/900, không phải đường chết.

> ⚠️ **R1 ở v1 là ablation truy hồi thuần.** Đổi truy hồi là đổi ngữ cảnh, mà chưa sinh
> lại câu trả lời dưới ngữ cảnh R1. **Cấm** phát biểu *"R1 làm WDA biến mất"*. Câu duy
> nhất được nói là về `R@5` / thứ hạng / mức phơi nhiễm.

**R1 mạnh không phải là gian lận.** Số hiệu nằm trong câu hỏi vì chính người dùng nêu
ra. Nếu R1 gần như xoá sạch lỗi truy hồi thì đó là câu trả lời cho một câu hỏi kiến
trúc thật: *khi định danh chuẩn đã có sẵn, hệ production nên dùng tín hiệu đó ngay ở
truy hồi hay chờ verifier sửa sau khi sinh?* Kết quả đó **tốt**, không phải thất bại.

---

## 2. Chỉ số — chốt trước khi chạy

| | |
|---|---|
| **chính** | **`R@5`** — passage vàng có nằm trong top-5 không |
| phụ | `R@1`, `MRR`, `gold_rank` (∞ nếu không có trong top-k), `latency/query` |

**Chẩn đoán, sát cơ chế của luận văn:**

| | |
|---|---|
| `wrong_doc_exposure@5` | bao nhiêu trong 5 passage thuộc văn bản **khác** văn bản đích |
| `collision_doc_exposure@5` | *(chỉ `exact`)* top-5 có passage thuộc `collision_docs` của câu hỏi không |

Hai cái này là **chẩn đoán**, không được tự nâng thành giả thuyết mới.

---

## 3. Lưới ứng viên — hữu hạn, liệt kê hết ở đây

**Cấm** thêm cấu hình sau khi đã thấy kết quả DEV.

| trục | các giá trị | số |
|---|---|---|
| tokenizer BM25 | `syllable` (hạ chữ, tách theo khoảng trắng/dấu câu) · `word` (`underthesea.word_tokenize`) | 2 |
| model dense | `intfloat/multilingual-e5-base` — **cố định, không phải trục lưới** | 1 |
| hoà trộn | `rrf_k60` · `weighted_a30` · `weighted_a50` · `weighted_a70` | 4 |

→ **đúng 8 cấu hình.** `weighted_aXX` = `α·dense_norm + (1−α)·bm25_norm` với chuẩn hoá
min–max trong từng truy vấn; `rrf_k60` = `Σ 1/(60 + rank)`.

**Model dense ghim:**

```
intfloat/multilingual-e5-base
revision d128750597153bb5987e10b1c3493a34e5a4502a
dim 768 · max_seq_length 512 · fp32 · 1,12 GB VRAM
tiền tố e5 bắt buộc: "query: " / "passage: "
```

Chọn theo phần cứng (4,3 GB VRAM) và vì nó nhận **văn bản thô**, nên lựa chọn tokenizer
BM25 độc lập với nó — lưới vẫn là giai thừa sạch. **Không** grid nhiều model embedding:
Amendment gốc đã chốt "chọn model nào, ghi vào manifest, không đổi giữa các arm".

**Hạn chế đã biết — đo lại bằng chính tokenizer của E5, không phải proxy:**

Bản đầu của file này ghi *"passage trung bình ~554 token > 512"*. **Sai**: 554 là số của
`cl100k_base` đếm trên **riêng `text`**, còn giới hạn 512 là của `XLMRobertaTokenizer`
đếm trên **cả chuỗi đã index**. Hai tokenizer khác nhau, hai chuỗi khác nhau — không so
được. Đo đúng trên 18.678 passage (`"passage: " + doc_num+doc_title+heading+text`):

| | token |
|---|---|
| trung vị | **248** |
| p75 / p90 | 398 / 623 |
| p99 / max | 1.741 / 67.362 |
| **bị cắt ở 512** | **2.800/18.678 = 15,0%** |

`cl100k` đếm tiếng Việt gấp ~2× SentencePiece của XLM-R, nên hạn chế **nhẹ hơn nhiều**
so với bản ghi cũ: đa số passage lọt trọn, 15% mất phần đuôi.

Vẫn không bù bằng chunking ở v1 — thêm chunking là thêm một trục lưới không khai báo.

---

## 4. Luật chọn — viết trước khi thấy số DEV

Chọn trên **DEV 60 câu, gộp cả ba tầng**, chế độ **R0** (R1 là ablation của cùng bộ
truy hồi, không phải ứng viên riêng).

```
1. R@5 cao nhất
2. hoà  -> MRR cao hơn
3. hoà  -> latency/query thấp hơn
4. hoà  -> mã cấu hình nhỏ nhất theo thứ tự chữ cái   (chốt hạ tất định)
```

**Cách đo latency (sửa 23/08, trước khi đọc số DEV):** bản đầu lấy *tổng thời gian chia
n* trong một lần chạy — cấu hình chạy trước bị phạt vì phải làm ấm cache. Nay: bỏ qua
**3 truy vấn làm ấm**, đo **từng truy vấn**, báo **trung vị** (và p90). Latency là một
bậc trong luật chọn nên phép đo phải sạch.

Cấm nhìn bảng rồi chọn chỉ số nào thuận lợi.

---

## 5. Được sửa lỗi, không được tinh chỉnh lén

Phát hiện **bug implementation** thì được sửa và chạy lại, nhưng phải ghi vào
`retrieval_manifest.json`:

```
bug · nguyên nhân · bản sửa · những cấu hình bị ảnh hưởng
```

Sửa bug ≠ chỉnh siêu tham số. Ghi rõ để người đọc tự phân biệt được.

---

## 6. Cấm mọi heuristic theo từng văn bản

DEV rời main ở khoá `(số hiệu, Điều)` nhưng **dùng chung văn bản** (48/48) — đã khai báo
ở `data/splits_manifest.json` là hạn chế không tránh được. Vì vậy càng phải cấm:

- trọng số riêng cho một luật cụ thể
- nhánh đặc biệt theo `doc_num` nhìn thấy trong DEV
- thêm stopword/từ khoá chỉ vì một văn bản DEV nào đó trượt

Chỉ được chỉnh **hành vi truy hồi toàn cục**.

**Bộ thử văn bản lạ (thăm dò):** 9 văn bản CHL chưa hề xuất hiện trong main 900 (26
passage). Không cân bằng, **không dùng để chọn cấu hình** — chỉ để xem cấu hình đã chọn
có sụp hoàn toàn trên văn bản chưa gặp hay không.

---

## 7. Đóng băng sau khi chọn

Commit `retrieval_manifest.json` gồm: cấu hình · tokenizer · model + revision · tham số
BM25 · tham số hoà trộn · `top_k` · trường đánh chỉ mục · luật chọn · **kết quả DEV** ·
hash nguồn.

Sau commit đó: **không chỉnh retriever dựa trên MAIN.**

---

## 8. Thứ tự còn lại

```
contract này (đóng băng)
  → retrieval.py + test           ← offline, $0
  → chạy 8 cấu hình trên DEV      ← cục bộ, $0
  → chọn theo luật ở mục 4 → FREEZE
  → TOKEN-PILOT 20 câu với top-5 THẬT  ← chỉ đọc usage_metadata
  → cập nhật ngân sách
  → chạy truy hồi trên MAIN 900 ĐÚNG MỘT LẦN
      -> retrieval_main_r0.jsonl · retrieval_main_r1.jsonl · retrieval_manifest.json
  → generator → gate + repair → C1/C2 → trial
```

Mỗi dòng của artifact main lưu: `qid` · `rank` · `doc_num` · `article` · `score` ·
`gold_at_1` · `gold_at_5` · `latency` — đủ để dựng lại.

Sau khi main chạy: không chỉnh retriever nữa. Phát hiện lỗi logic nghiêm trọng thì ghi
**protocol deviation**, không lặng lẽ chạy lại.
