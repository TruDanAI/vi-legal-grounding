# P-D2 / Bản sửa đổi 02 — sửa đặc tả G2′ sau khi tự kiểm S1 trượt

**Soạn:** 26/08/2026 · **Trạng thái:** **G2′ chưa sinh ra một con số giả thuyết nào.**
`gate_g2_prime.py` dừng ở S1 và `return` trước khi tính H-G2′, F1′, F2′.

---

## 1. Chuyện gì đã xảy ra

Bản sửa đổi 01 §3 đăng ký tự kiểm **S1**: *"G2′ là tập cha thực sự của G2 chặt: mọi đơn
vị đạt chặt phải đạt G2′."*

**S1 trượt: 453/674.**

Nguyên nhân, xác minh trên `exact-02_2011_QH13-12`:

```
quote đạt CHẶT   : "1. người khiếu nại có các quyền sau đây: a) tự mình khiếu nại…"
joined của G2′   : "điều 12. quyền, nghĩa vụ… người khiếu nại có các quyền sau đây: tự mình…"
```

Model **giữ** marker (`1. `, `a) `); `joined` của G2′ **bỏ** marker. Hai chuỗi lệch nhau,
nên G2′ từ chối chính thứ mà bộ chặt đã chấp nhận.

**Đây là lỗi đặc tả của bản sửa đổi 01, không phải phát hiện thực nghiệm.** §2 bước 3
chỉ lo trường hợp model **bỏ** marker (181 ca) và bỏ quên trường hợp model **giữ** marker
— vốn là **đa số** (674 ca đạt chặt).

## 2. Vì sao được sửa

S1 được đăng ký ở bản sửa đổi 01 §3 chính xác để bắt loại lỗi này, và mệnh đề đăng ký
trước ghi *"Nếu trượt → Dừng. Bộ phân đoạn sai."* — tức S1 phân loại đây là **khiếm
khuyết thực thi**, không phải kết quả.

Quan trọng, và là chỗ khác hẳn vụ F1 ở `../RESULTS-D2.md` §8: **chưa có con số giả thuyết
nào được nhìn thấy.** Chương trình dừng trước H-G2′. Không có kết quả nào để sửa đặc tả
theo hướng có lợi.

## 3. Đặc tả mới — thay §2 bước 3 của bản sửa đổi 01

Phân đoạn giữ nguyên (S2 đã đạt: **0/18 688 đoạn mất mát**). Đổi bước khớp:

Dựng **hai** chuỗi nối từ **cùng một** danh sách đơn vị và **cùng một** bản đồ offset:

| chuỗi | cách dựng |
|---|---|
| `joined_full` | nối nội dung đơn vị **kèm marker** — tái tạo thân Điều |
| `joined_bare` | nối nội dung đơn vị **bỏ marker** — bản sửa đổi 01 |

```
G2′ đạt ⟺ len(q) ≥ MIN_QUOTE_CHARS  và  ( q ⊂ joined_full  hoặc  q ⊂ joined_bare )
```

Thử `joined_full` trước. Đơn vị được quy kết lấy từ bản đồ offset của chuỗi đã khớp, nên
**quy kết khoản được giữ ở cả hai nhánh** — đó vẫn là điểm phân biệt G2′ với bộ nới.

`match_mode` (`full` | `bare`) được ghi vào báo cáo, để biết mỗi ca đạt theo nhánh nào.

## 4. Điều KHÔNG đổi

- Ngưỡng **H-G2′ ≥ 70 %** — nguyên văn.
- **F1′** đối chứng mồi, ngưỡng **0,1 %** — nguyên văn.
- **F2′** kiểm đột biến, bốn phép, ngưỡng **5 %** — nguyên văn.
- **S1**, **S2** — nguyên văn. S1 phải đạt sau bản sửa này; nếu vẫn trượt thì dừng tiếp.
- Bộ so sánh **chặt** vẫn là chính. Không con số nào của `../RESULTS-D1.md` /
  `../RESULTS-D2.md` bị viết lại. Vẫn **$0,00**.

## 5. Ghi nhận

Nếu sau bản sửa này một phản chứng kích hoạt, G2′ **bị bác bỏ**, và sẽ không có bản sửa
đổi 03 nào nới ngưỡng. Ngưỡng đã chốt ở bản sửa đổi 01 và đứng nguyên.
