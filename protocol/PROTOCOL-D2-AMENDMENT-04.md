# P-D2 / Bản sửa đổi 04 — `joined_full` phải tái tạo NGUYÊN VĂN

**Soạn:** 26/08/2026 · **Trạng thái:** **G2′ vẫn chưa sinh ra một con số giả thuyết nào.**
Chương trình vẫn dừng ở S1, trước H-G2′, F1′, F2′.

---

## 1. Ba lần S1 trượt là **một** lỗi

| lần | biểu hiện | gốc |
|---|---|---|
| 453/674 (sđ 02) | `joined` bỏ hết marker, quote giữ marker | hai vế khác nhau |
| 2/674 (sđ 03) | thân Điều được vá `6\n.`→`6.`, quote thì không | hai vế khác nhau |
| 2/674 (sđ 04) | `joined_full` nối bằng marker **đã chuẩn hoá** (`4 .`→`4.`), quote giữ `4 .` | hai vế khác nhau |

Bằng chứng lần này, `near-49_2019_QH14-3` — **quote và thân Điều giống nhau từng byte**:

```
QUOTE raw : 't động xuất cảnh, nhập cảnh.\n\n4 . Mọi hành vi vi phạm pháp l'
BODY  raw : 't động xuất cảnh, nhập cảnh.\n\n4 . Mọi hành vi vi phạm pháp l'
```

Model chép đúng từng ký tự. G2′ vẫn từ chối, vì `segment_article` lưu marker đã bị
`re.sub(r"\s+","",…)` bóp thành `4.`, rồi `joined_full` dựng lại bằng bản bóp đó.

**Một gốc duy nhất: hai vế của phép so phải được chuẩn hoá y hệt nhau.** Ba lần S1 trượt
là ba mặt của cùng lỗi đó, và cả ba đều bị bắt **trước khi** có bất kỳ con số nào.

## 2. Sửa

`Unit` mang **hai** trường marker:

| trường | dùng cho |
|---|---|
| `marker_raw` | dựng `joined_full` — **nguyên văn như xuất hiện trong thân Điều** |
| `marker` | báo cáo quy kết khoản (`"4."`), đã chuẩn hoá cho người đọc |

`joined_full` là **bản tái tạo nguyên văn** của thân Điều, nên nó chỉ được dùng
`marker_raw`. Chuẩn hoá chỉ thuộc về tầng **trình bày**, không thuộc tầng **so sánh**.

## 3. Ranh giới tự đặt — có hiệu lực từ đây

Bản sửa đổi 03 §3 đã ghi: *"sau khi S1 và S2 đạt, mọi thay đổi tiếp theo với G2′ đều bị
cấm."* Bổ sung, chặt hơn:

> **Đây là lần sửa cuối được phép.** Nếu S1 vẫn không về 0 sau bản sửa đổi này, G2′
> **không được vá thêm**. Cách tiếp cận bị ghi là thất bại, `../RESULTS-D2.md` báo cáo đúng
> như vậy, và bộ so sánh chặt ở lại làm bộ duy nhất.

Ghi ra để về sau soi được rằng số lần vá là hữu hạn và đã định trước, chứ không phải vá
đến khi ra số đẹp.

## 4. Không đổi

**H-G2′ ≥ 70 %** · **F1′ ≤ 0,1 %** · **F2′ ≤ 5 %** · **S1** · **S2** · bộ chặt vẫn là
chính · không con số nào của `../RESULTS-D1.md` / `../RESULTS-D2.md` bị viết lại · **$0,00**.
