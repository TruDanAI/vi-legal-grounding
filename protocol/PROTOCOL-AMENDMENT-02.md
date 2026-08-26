# P-D1 — Bản sửa đổi 02

**Soạn:** 23/08/2026 · **Chưa trial nào chạy.** · **Commit TRƯỚC trial đầu tiên.**
**Sửa:** `PROTOCOL-AMENDMENT-01.md` (`0045fa8`). Không rewrite lịch sử.

Mọi con số trong file này in ra từ **`amendment_stats.py`** (`python amendment_stats.py`).
Amendment 01 tuyên bố các số "tái tạo được" nhưng **không commit script** — đó là vi phạm
chính triết lý *single source of truth* của repo. Sửa ở đây.

---

## 1. C2 sai logic: `WDA ⇔ G3` phải là `WDA ⇒ G3`

Amendment 01 viết `WDA ⟺ G3 vi phạm`. Sai.

```
WDA  = cited_doc != gold_doc  AND  cited_heading == gold_heading
G3   = cited_doc != doc_in_question            (= gold_doc)
```

Vế `heading` chỉ có ở WDA. Model dẫn **sai luật và sai luôn tiêu đề** thì vi phạm G3
nhưng **không** phải WDA.

> **Đúng là:** G3 có **recall 100% theo cấu trúc đối với WDA** (trên trích dẫn parse
> được), nhưng **precision của G3 đối với WDA không phải 100%**.

Sửa như vậy còn **thêm** được một phân rã có ích, phải báo cáo tách:

```
G3 violations
├── WDA                          (sai văn bản, đúng tiêu đề)
└── other wrong-document errors  (sai văn bản, sai cả tiêu đề)
```

Tỉ lệ giữa hai nhánh là một con số chưa ai đo, và nó nói thẳng rằng lỗi quy kết có
"bám tiêu đề" hay không.

## 2. Bảng ở mục B **không phải MDE**, và không được dùng làm ngưỡng hậu kiểm

Amendment 01 gọi `1,96 × √(2p(1−p)/n)` là "MDE". Sai tên: đó là **critical difference**
ở α=0,05, **không chứa power**.

MDE thật (α=0,05 hai phía, power 80%, n=100/nhóm) lớn hơn nhiều:

| tỉ lệ nền | critical difference | **MDE thật (power 80%)** |
|---|---|---|
| 3% | 4,7 pp | **11,0 pp** |
| 5% | 6,0 pp | **12,4 pp** |
| 10% | 8,3 pp | **15,0 pp** |
| 20% | 11,1 pp | **17,9 pp** |
| 30% | 12,7 pp | **19,3 pp** |

*(Phản biện tính ra 10,2 / 11,9 / 14,7 / 17,8 / 19,2 — lệch 0,3–0,8 pp do biến thể công
thức phương sai gộp. Kết luận không đổi.)*

Và bỏ hẳn công thức `ngưỡng = max(2 × nhiễu, MDE)` ở C7. Trộn ba đại lượng khác mục đích:

| | dùng khi nào | dùng để làm gì |
|---|---|---|
| **power / MDE** | **trước** trial | chọn cỡ mẫu |
| **KTC 95%** (bootstrap có cặp / Wilson) | **sau** trial | phán quyết giả thuyết |
| **biên độ giữa các lần chạy** | sau trial | mô tả độ ổn định, **không** suy diễn |

Không đại lượng nào thay được đại lượng nào.

## 3. Hệ quả của mục 2: thiết kế hiện tại **thiếu power** cho H1

`n=100/tầng` chỉ đủ power cho hiệu **≥15 pp** ở tỉ lệ nền 10%. Cỡ mẫu cần:

| nền | hiệu muốn bắt | n/nhóm | tổng 3 tầng |
|---|---|---|---|
| 10% | +5 pp | 686 | 2.058 |
| 10% | **+8 pp** | **295** | **885** |
| 10% | +10 pp | 199 | 597 |
| 10% | +15 pp | 100 | 300 |

Kho đủ: sau khi lọc CHL còn `exact` **1.527**, `near` ~1.312, `none` ~4.506 → trần thực
tế ~1.300/nhóm.

**Đề xuất phân bổ lại, chi phí sinh KHÔNG đổi.** Vì C8 đã chốt đơn vị phân tích là
**câu hỏi**, còn lần chạy chỉ là **đo lặp**, nên với H1:

```
hiện tại :  300 câu × 3 lần  =  900 lượt sinh  →  ~300 đơn vị hiệu dụng
đề xuất  :  900 câu × 1 lần  =  900 lượt sinh  →  ~900 đơn vị hiệu dụng
           + 100 câu con × 3 lần (~200 lượt)   →  ước lượng độ ổn định
```

Cùng ngân sách, power H1 gấp ~3 lần, vẫn giữ được số đo nhiễu. Ba lần chạy trên **toàn
bộ** 300 câu là cách tiêu ngân sách kém hiệu quả nhất cho một giả thuyết mà đơn vị là
câu hỏi.

> ⚠️ **Đây là quyết định của tác giả, không phải sửa lỗi.** Nó đổi `PROTOCOL.md §7`.
> Đổi cỡ mẫu dựa trên tính toán power là hợp lệ (chưa có dữ liệu kết quả nào), khác hẳn
> với đổi trục phân tầng sau khi nhìn phân bố — thứ đã bị bác ở mục 6.

## 4. R1 **không** $0 nếu muốn kết luận về WDA

Amendment 01 nói đối chứng R1 dùng lại output có sẵn, $0. Sai: đổi truy hồi → đổi
context → output Arm A không còn đại diện cho R1.

> **Chốt cho v1: R1 là ablation CHỈ ở tầng truy hồi.**
>
> | | đo được | chi phí |
> |---|---|---|
> | **R1 retrieval-only** ✅ chọn | `R@5`, hạng của passage vàng, mức phơi nhiễm va chạm | **$0**, chạy cục bộ |
> | R1 end-to-end | `WDA` | phải sinh lại toàn bộ — ngoài phạm vi v1 |
>
> Cấm phát biểu *"R1 làm WDA gần biến mất"* nếu chỉ chạy retrieval-only. Câu được phép
> nói là: *"truy hồi nhận biết định danh đưa passage vàng vào top-5 ở X% ca so với Y%"*.

## 5. `DG-strict` phải bám định nghĩa của bài gốc, không bám độ giống thân Điều

Amendment 01 định nghĩa `DG-strict` = WDA mà thân Điều được dẫn *"thật sự trả lời được
câu hỏi"*. Lệch khỏi bài gốc.

Bài gốc: model **relay chính xác** bằng chứng của thực thể Y, rồi **gán** nó cho thực thể
X. Không đòi hỏi thân Điều của X và Y giống nhau.

> **Định nghĩa thay thế — `DG-strict` là WDA thoả cả ba:**
>
> | | |
> |---|---|
> | a | các khẳng định trong câu trả lời **được hậu thuẫn** bởi passage sai đã dẫn |
> | b | câu trả lời **quy** các khẳng định đó cho văn bản người dùng hỏi |
> | c | lỗi **không** cần đến nội dung bịa đặt nào |

Thí nghiệm Jaccard ở A2 **giữ nguyên giá trị** — nó chứng minh *"cùng tiêu đề ≠ cùng nội
dung"*, tức bác bỏ cách gọi `DG` cũ. Nhưng **không** được biến độ giống thân Điều thành
tiêu chí của `DG-strict`.

## 6. `unsafe delivery`: chốt fail-closed, và hạ H2′-b xuống chỉ số vận hành

Amendment 01 ngụ ý `PARSE_FAIL` → giao cho người dùng. Một cổng an toàn hợp lý phải
**fail-closed**.

> **Chính sách giao hàng — chốt trước khi viết gate:**
>
> | trạng thái | hành động |
> |---|---|
> | `PASS` | giao |
> | vi phạm `G1`/`G2`/`G3` | sửa 1 lượt → kiểm lại → đạt: giao / không đạt: **chặn** |
> | `NO_CITATION` / `PARSE_FAIL` | sửa 1 lượt → kiểm lại → đạt: giao / không đạt: **chặn** |
> | cảnh báo `G4` | giao, **ghi nhận** |
>
> `unsafe_delivery` = output **đã giao** mà sau đó bị chấm `WDA`.

Dưới fail-closed, `unsafe_delivery` của Arm B có thể xấp xỉ 0. Điều đó **bình thường** —
nên **H2′-b hạ xuống thành chỉ số an toàn vận hành, không phải giả thuyết**. Kết quả
empirical đáng giá còn lại là **H2′-a: tỉ lệ sửa đúng trong một lượt**.

---

## 7. Ba quyết định của tác giả — ghi vào protocol

| | quyết định |
|---|---|
| **Trục phân tầng** | Giữ `exact / near / none` làm **H1 khẳng định**. `collision_count` là **phân tích thứ cấp liều–đáp ứng**. Lý do: đổi trục chính sau khi đã nhìn phân bố là thiết kế theo dữ liệu, dù chưa chạy trial |
| **C2 judge có mục tiêu** | **Có.** Nếu vượt ngân sách: chạy C2 trên **toàn bộ ca WDA + nhóm chứng sạch ghép cặp**, thay vì cả 900 lượt |
| **`DG-strict` chấm bằng gì** | **Người soát**, không dùng LLM làm đáp án vàng. Ít ca thì soát hết; nhiều thì **đăng ký cỡ mẫu trước**. Rubric ngắn, và **che nhãn** gold/wrong khỏi người soát nếu làm được |

---

## 8. Giữ nguyên từ Amendment 01

Lọc `exact` về CHL (confound 52/48 phá H1) · tách `WDA` khỏi `DG` · G4 chỉ ghi nhận ·
tách `PARSE_FAIL` khỏi `FAB` · đơn vị phân tích = `qid` · một lần sinh / hai lượt chấm
(`B-detect` + `B-repair`) · sửa `PROTOCOL.md:79` 164→163 · lưu bằng chứng `near`
(`nearest_heading`, `nearest_doc`, `max_jaccard`) · chốt chi bằng máy · log tham số tool.

## 9. Việc tiếp theo

```
Amendment 02 (file này)
  → contract của scorer                 ← đóng băng schema trước khi code
  → fixture tổng hợp
  → scorer
```

Không quay lại bàn kiến trúc sau bước này.
