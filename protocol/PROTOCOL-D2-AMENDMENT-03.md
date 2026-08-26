# P-D2 / Bản sửa đổi 03 — chuẩn hoá marker phải áp cho CẢ HAI phía

**Soạn:** 26/08/2026 · **Trạng thái:** **G2′ vẫn chưa sinh ra một con số giả thuyết nào.**
`gate_g2_prime.py` tiếp tục dừng ở S1 và `return` trước H-G2′, F1′, F2′.

Bản sửa đổi này **không** đổi ngưỡng, không đổi phản chứng, không đổi tự kiểm.

---

## 1. S1 sau bản sửa đổi 02: 453 → **2**

Hai ca còn lại: `exact-27_2018_QH14-3`, `near-49_2019_QH14-3`.

Nguyên nhân, xác minh trên cả hai:

```
quote của model : "… mốc đo đạc cơ sở chuyên ngành. 6 . h ệ t ọa độ quốc gia …"
joined_full     : "… mốc đo đạc cơ sở chuyên ngành. 6. h ệ t ọa độ quốc gia …"
```

Model **chép lại nguyên văn chỗ marker bị tách của kho** (`6\n.` → sau khi gộp khoảng
trắng thành `6 . `). Bộ chặt đạt vì nó so chuỗi thô với chuỗi thô — **cả hai phía đều
mang cùng khiếm khuyết**. G2′ trượt vì bản sửa đổi 01 §2 bước 1 vá marker bị tách **cho
thân Điều** mà không vá cho quote.

## 2. Sửa

Phép vá marker bị tách được nâng lên thành **chuẩn hoá dùng chung**, áp **giống hệt** cho
cả hai phía trước khi so:

```
_pre(t) = _SPLIT_MARKER.sub(r"\1\2", t)          # "6\n." -> "6."

G2′ so  normalise_quote(_pre(quote))   với   normalise_quote(_pre(article body))
```

Đây không phải luật mới; đây là áp đúng luật đã đăng ký ở §2 bước 1 cho **cả hai** vế.
So một chuỗi đã làm sạch với một chuỗi chưa làm sạch là lỗi thực thi, cùng lớp với lỗi
mà bản sửa đổi 02 đã sửa: **hai bên của một phép so phải được chuẩn hoá như nhau.**

## 3. Vì sao vẫn được sửa ở giai đoạn này

- **Chưa có kết quả nào để chỉnh theo.** Chương trình dừng ở S1; H-G2′, F1′, F2′ chưa chạy.
- S1 được đăng ký (bản sửa đổi 01 §3) đúng để bắt loại lỗi này, và mệnh đề đăng ký trước
  phân loại nó là **khiếm khuyết thực thi**, không phải kết quả.
- **Không ngưỡng nào bị đụng.** Bản sửa đổi 02 §5 cấm nới ngưỡng sau khi phản chứng kích
  hoạt; ở đây không phản chứng nào kích hoạt và không ngưỡng nào đổi.

Ranh giới tự đặt, ghi ra để sau này soi được: **sau khi S1 và S2 đạt, mọi thay đổi tiếp
theo với G2′ đều bị cấm.** Số ra sao thì báo vậy.

## 4. Không đổi

**H-G2′ ≥ 70 %** · **F1′ ≤ 0,1 %** · **F2′ ≤ 5 %** · **S1** · **S2** · bộ so sánh chặt
vẫn là chính · không con số nào của `../RESULTS-D1.md` / `../RESULTS-D2.md` bị viết lại · **$0,00**.
