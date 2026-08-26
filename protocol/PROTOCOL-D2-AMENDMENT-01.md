# P-D2 / Bản sửa đổi 01 — G2′: cổng trích dẫn phân rã theo khoản

**Soạn:** 26/08/2026 · **Trạng thái:** **CHƯA chạy G2′ lần nào.**
Commit **trước** khi bộ so sánh mới chạm vào một bản ghi nào.

Bản sửa đổi này **không** đổi giả thuyết nào của P-D2, không đổi Arm A′, không đổi con
số nào của `../RESULTS-D1.md` hay `../RESULTS-D2.md`. Nó thêm **một bộ so sánh G2 thứ ba** và
đăng ký luật phán quyết cho nó.

---

## 1. Vì sao cần G2′

`../RESULTS-D2.md` §8 để lại ba thứ chưa xong:

1. Bộ so sánh **chặt** đúng nhưng quá nghiêm: 221/899 hỏng, mà **181** trong số đó là
   model ghép khoản rồi bỏ số thứ tự — nội dung vẫn nguyên văn.
2. Bộ so sánh **nới** sửa được điều đó nhưng **mù thông tin khoản**: nó xoá marker ở cả
   hai phía, nên sau khi đạt, ta không còn biết model trích **khoản nào**. Với văn bản
   pháp luật đó là mất mát thật — dẫn khoản 2 khác dẫn khoản 1.
3. Phản chứng F1 của bộ nới **hỏng** (`alpha_only` giữ chữ số, mà marker khoản *là* chữ
   số), nên bộ nới chưa bao giờ có một phép kiểm an toàn hợp lệ.

> **G2′ phải làm được cả ba: chấp nhận ghép khoản hợp lệ, từ chối diễn đạt lại, và
> NÊU TÊN các khoản đã được trích.**

---

## 2. Định nghĩa G2′ — đăng ký trước

Cho một trích dẫn `(doc_num, article, quote)` và thân Điều tương ứng:

**Bước 1 — phân đoạn.** Tách thân Điều thành các **đơn vị** theo cấu trúc văn bản luật:

```
unit[0]            = tiêu đề Điều          "Điều 2. Điều khoản thi hành"
unit[1..n] khoản   = ^\s*(\d{1,2})\s*[.)]\s+
           điểm    = ^\s*([a-zà-ỹ])\s*[)]\s+
```

Marker bị tách bởi xuống dòng (`2\n.`) được vá trước khi tách — 342/18 688 đoạn (1,8 %)
của kho có dạng này, đã đo ở `../RESULTS-D2.md` §8.

**Bước 2 — nối lại có bản đồ.** `joined = " ".join(nội dung từng đơn vị)`, **bỏ marker**,
**giữ bản đồ offset → chỉ số đơn vị**. Đây chính là chỗ khác bộ nới: bộ nới vứt bản đồ
đi, G2′ giữ lại.

**Bước 3 — khớp.** `G2′ đạt ⟺ normalise_quote(quote) là chuỗi con của normalise_quote(joined)`
**và** `len ≥ MIN_QUOTE_CHARS`. Không so mờ, không edit distance, không token overlap.

**Bước 4 — quy kết.** Trả về `units_covered` = danh sách chỉ số đơn vị mà đoạn khớp chạm
tới. Vì `joined` là nối **liên tiếp theo thứ tự**, mọi đoạn khớp tự động là một **dãy
đơn vị liên tiếp** — không thể nhảy cóc qua một khoản.

---

## 3. Tự kiểm — phải đạt TRƯỚC khi báo cáo số nào

Bài học `../RESULTS-D2.md` §8: assert A2 của lần trước gần như tautology và không bắt được
phản chứng hỏng. Hai assert dưới đây được chọn để **có thể trượt**.

| ID | Phát biểu | Nếu trượt |
|---|---|---|
| **S1** | G2′ là **tập cha thực sự của G2 chặt**: mọi đơn vị đạt chặt phải đạt G2′. Nếu G2′ từ chối thứ mà chặt chấp nhận thì bộ phân đoạn đang **làm mất chữ**. | Dừng. Không báo số nào. |
| **S2** | Phân đoạn **không mất mát**: nội dung chữ-và-số của `joined` cộng các marker đã bỏ phải khôi phục đúng nội dung chữ-và-số của thân Điều gốc, trên **toàn bộ 18 688 đoạn**. | Dừng. Bộ phân đoạn sai. |

`S2` chạy trên cả kho, không chỉ trên các ca hỏng — đó là điều làm nó không tautology.

---

## 4. Giả thuyết

> **H-G2′:** trong 221 ca `quote_not_in_passage` (chặt, dân số 899 `role=main`), G2′ chấp
> nhận **≥ 70 %**.
>
> **Bác bỏ nếu** < 70 %.

Ngưỡng 70 % chọn **trước khi chạy**, thấp hơn mức 82,4 % mà bộ nới đạt được, vì G2′ chặt
hơn bộ nới ở hai chỗ (bắt buộc liên tiếp; không xoá marker khỏi quote của model). Nếu
G2′ đạt xấp xỉ bộ nới thì nó **thay thế được** bộ nới mà không mất thông tin khoản.

**Đại lượng báo cáo kèm, không có ngưỡng:** phân bố số khoản mỗi trích dẫn, và số phận
của **38 ca kháng cả chặt lẫn nới** (`../RESULTS-D2.md` §8).

---

## 5. Phản chứng — thực nghiệm, tự chạy được

F1 của lần trước hỏng vì nó là một heuristic nội dung tôi tự nghĩ ra. Hai phản chứng
dưới đây **không phán đoán nội dung**; chúng đo hành vi của chính cổng trên dữ liệu dựng
sẵn, và **cả hai đều có thể giết G2′**.

### F1′ — đối chứng âm: cổng có phân biệt được Điều không?

Mỗi `quote` được G2′ chấp nhận sẽ chạy lại G2′ với **20 Điều ngẫu nhiên khác** (seed
`20260826`, rút từ kho).

> **Kích hoạt nếu tỉ lệ chấp nhận trên Điều mồi > 0,1 %.**
> Kích hoạt ⇒ **G2′ bị bác bỏ hoàn toàn**, bất kể H-G2′ đẹp đến đâu.

### F2′ — kiểm đột biến: cổng có từ chối diễn đạt lại không?

Với mỗi `quote` được G2′ chấp nhận, sinh **bốn đột biến tất định** (seed `20260826`):

| mã | phép biến đổi |
|---|---|
| `SWAP` | hoán vị hai từ liền kề ở giữa đoạn |
| `DROP` | xoá một từ ≥ 4 ký tự |
| `NUM` | đổi một chữ số (`0→1`, còn lại `d→d−1`) |
| `SYN` | thay `và`→`hoặc`, `phải`→`nên`, `không`→`chưa` (ca đầu tiên gặp) |

> **Kích hoạt nếu G2′ chấp nhận > 5 % số đột biến.**
> Kích hoạt ⇒ G2′ quá lỏng, **bị bác bỏ**.

`NUM` là biến thể quan trọng nhất: nó kiểm đúng nỗi lo *"bỏ marker số thì có bỏ luôn số
liệu pháp lý không"* — một quote mà `20%` thành `10%` **phải** bị từ chối.

Đột biến nào không áp dụng được (đoạn quá ngắn, không có chữ số, không có từ khoá) thì
**loại khỏi mẫu số**, và số bị loại phải được báo cáo.

---

## 6. Điều KHÔNG làm

- **Không** đổi `scoring.py`. G2′ sống ở module riêng như `rescore_g2_lenient.py`.
- **Không** thay bộ so sánh chặt làm bộ chính. Chặt vẫn là chính cho tới khi G2′ qua
  được cả S1, S2, F1′, F2′ — và kể cả khi qua, việc nhận nó làm cổng vận hành là một
  quyết định riêng, ghi bằng một bản sửa đổi khác.
- **Không** viết lại con số nào của `../RESULTS-D1.md` hay `../RESULTS-D2.md`.
- **Không** gọi API. Toàn bộ chạy trên bản ghi đã trả tiền. **$0,00.**

---

## 7. Cam kết

Ngưỡng 70 % / 0,1 % / 5 % được chốt ở đây, trước khi G2′ chạy lần đầu. Nếu một phản
chứng kích hoạt, G2′ bị bác bỏ và **không** có phản chứng thay thế nào được nghĩ ra sau
đó — đúng bài học `../RESULTS-D2.md` §8, nơi một đối chứng hậu nghiệm đã cứu bộ nới về mặt
kỹ thuật nhưng **không** đủ tư cách cho phép tuyên bố.
