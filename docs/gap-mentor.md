# Gặp mentor — câu hỏi + cách giải thích dự án

Mentor: AI engineer, mạnh về **computer vision, quant research, thuật toán, model**, có đi dạy.

> **Nguyên tắc số 1: đừng hỏi anh ấy về RAG / LLM / embedding.** Không phải lane của
> anh ấy. Nhưng **quant research chính là nghề "làm sao để không tự lừa mình bằng
> số"** — và đó đúng là đồ án của bạn. Hỏi đúng chỗ anh ấy có thẩm quyền.

---

## Phần 0 — Mở đầu 30 giây (học thuộc)

> *"Em làm đồ án về một kiểu lỗi khi AI trích dẫn: nó dẫn nguồn **có thật**, nội dung
> **đúng**, nhưng thuộc về **văn bản khác**. Mọi phép kiểm tự động hiện nay đều chấm
> câu đó là đạt.*
>
> *Em đo nó trên văn bản luật Việt Nam — trong kho 306 luật, riêng tiêu đề "Giải thích
> từ ngữ" xuất hiện ở **196 văn bản**, nên bẫy có sẵn, không cần cấy.*
>
> *Em **đăng ký trước giả thuyết vào git trước khi chạy thí nghiệm đầu tiên.**"*

Câu cuối là câu làm một người quant ngồi thẳng lưng lên. Đừng bỏ.

---

## Phần 1 — 10 câu hỏi

### Nhóm 1 — đo lường (thế mạnh thật của anh ấy)

**1.** *"Trong quant, backtest đẹp mà chạy live thì lỗ là chuyện thường. Anh làm gì để
biết một kết quả là **thật**? Anh có đăng ký trước giả thuyết bao giờ chưa, hay chỉ
dựa vào out-of-sample?"*
→ Câu mạnh nhất. Nghe xem anh ấy có nhắc **look-ahead bias** không — nếu có, hỏi tiếp
phiên bản của nó trong bài toán của bạn là gì.

**2.** *"Anh xác định 'chênh bao nhiêu thì mới đáng tin' như thế nào? Anh từng thấy
team nào công bố cải thiện mà thực ra nằm trong nhiễu chưa?"*
→ Bạn đã có luật nhiễu `2 × sàn đo được`. Hỏi để **kiểm chứng**, không phải học lại.

**3.** *"Khi kết quả bác bỏ chính giả thuyết anh bỏ 2 tháng theo đuổi — anh xử lý sao?
Trong công ty người ta phản ứng thế nào với một kết quả âm?"*
→ H3 của bạn có thể giết tiền đề cả dự án. Cần biết thực tế người ta đối xử với kết
quả âm ra sao.

### Nhóm 2 — thực tế đi làm

**4.** *"Một tuần điển hình của anh, thời gian thực sự đi đâu? Bao nhiêu phần trăm là
động vào model?"*
→ Nếu dưới 30%, hỏi tiếp: *"vậy 70% kia là gì?"* — 70% đó mới là nghề.

**5.** *"Một dự án AI trong công ty bắt đầu từ đâu — business đặt hàng hay team đề
xuất? Người ký duyệt có hiểu kỹ thuật không, và anh thuyết phục họ bằng cái gì?"*
→ Đúng đường Solution Architect bạn nhắm.

**6.** *"Anh từng thấy dự án AI nào chết chưa? Nó chết vì model kém, hay vì cái khác?"*
→ Gần như luôn là "cái khác".

### Nhóm 3 — anh ấy là người đi dạy, đã chấm nhiều đồ án

**7.** *"Đồ án của em như em vừa mô tả. So với các đồ án anh từng chấm, nó nằm ở đâu?
Và **điểm yếu chí mạng** anh nhìn ra ngay là gì?"*
→ ⚠️ Hỏi xong thì **im lặng nghe hết**. Đừng đỡ lời, đừng giải thích. Anh ấy chê chỗ
nào, đó là thứ đắt nhất bạn mang về.

**8.** *"Hội đồng hay hỏi câu gì mà sinh viên hay tạch nhất?"*

### Nhóm 4 — nghề và thị trường

**9.** *"Ở Việt Nam hiện tại, có công ty nào tuyển đúng vị trí 'LLM application
engineer' thật không, hay vẫn chỉ là 'backend biết gọi API'? Em nên nhắm job title nào
cho thực tế?"*

**10.** *"Nếu quay lại lúc anh năm 3, anh bỏ cái gì và làm gì thay vào?"*
→ Để cuối, khi anh ấy đã cởi mở.

### Dự phòng nếu còn thời gian

- *"Anh đánh giá một ứng viên junior trong 30 giây đầu nhìn CV bằng cái gì?"*
- *"Em nên đi sâu một thứ hay biết rộng nhiều thứ? Kiểu nào sống tốt hơn?"*
- *"Có thứ gì em đang tưởng là quan trọng mà thực ra không?"*

---

## Phần 2 — Định vị bản thân: em là dev, ops, hay cái gì?

### Câu trả lời 20 giây

> *"Em là **kỹ sư ứng dụng LLM** — em **không train model**, em ghép LLM với truy hồi
> và tool thành hệ chạy được. Khác biệt của em là **em chứng minh được nó chạy đúng
> bằng số**, chứ không chỉ demo cho vui. Đích 3–5 năm là **Solution Architect**."*

Ba mệnh đề: **không phải cái gì → là cái gì → khác biệt ở đâu.** Đừng nói dài hơn.

### Bản đồ vai — em ở ô nào

| Vai | Làm gì | Em? |
|---|---|---|
| ML / Research Engineer | train model, đọc paper, cải kiến trúc | ❌ **không, và không đua** |
| Data Engineer | pipeline, warehouse, Spark, dbt | ❌ |
| MLOps / Platform / SRE | k8s, Terraform, monitoring, on-call | ❌ biết sơ, chưa phải |
| Cloud Engineer | thiết kế hạ tầng, IAM, mạng, chi phí | ❌ em **dùng** cloud, không **dựng** cloud |
| **AI / LLM Application Engineer** | **ghép LLM + retrieval + tool thành hệ chạy được, đo được** | ✅ **đây** |
| AI Evaluation / Assurance | đo hệ AI, red-team, hồ sơ tuân thủ | ✅ **đang vô tình xây — ngách hiếm** |
| Solution Architect | chọn kiến trúc, cân đánh đổi, thuyết phục người ký duyệt | 🎯 **đích 3–5 năm** |

> **Đừng nói "em làm AI".** Câu đó không có nghĩa gì và người phỏng vấn sẽ mặc định
> bạn là loại thứ nhất — rồi hỏi về backprop, và bạn tạch oan.

### Nói thẳng cái em KHÔNG làm — đây là chỗ ăn điểm

> *"Em không train model. Chỗ đó cần GPU cluster và người có PhD, em không cạnh tranh
> nổi và cũng không cần. Giá trị của em nằm ở **tầng ứng dụng**: lấy model có sẵn,
> ghép thành hệ giải được việc thật, rồi **đo được là nó đúng**."*

Người nghe sẽ tin bạn hơn khi bạn tự khoanh vùng, thay vì nhận bừa.

### Đang có gì — chứng minh được, không phải kể

| | Bằng chứng |
|---|---|
| **Đã ship cho khách thật** | chatbot fanpage + dauthau.info — NLP luật, ranking tự viết, LLM chỉ là fallback |
| **Hiểu RAG từ gốc** | viết tay `chunk / cosine / retrieve / build_prompt`, **không dùng framework** |
| **Agent + tool + cổng chặn** | ReAct loop, 3 tool, một lối ra duy nhất qua `validate_report` |
| **Thiết kế thí nghiệm** ⭐ | đăng ký trước, sàn nhiễu, 3 arm, chỉ số có cả mặt hại (FB) |
| **Kỹ thuật ngữ liệu** | 306 văn bản → 18,678 passage, tự bắt 316 khoá trùng trước khi tiêu tiền |
| **Ý thức chi phí** | $/lần chạy, thang model, trần chi ghi trong protocol |
| **Kỷ luật tái lập** | ghim revision dataset, seed cố định, commit trước trial |

Dòng ⭐ là **moat** của bạn. Ai cũng nói "biết RAG". Rất ít người nói được *"tôi chứng
minh được nó đúng, và tôi biết cái giá của phép kiểm đó."*

### Đang thiếu gì — nói trước, đừng để bị moi

| Thiếu | Vì sao ảnh hưởng tuyển dụng |
|---|---|
| **API production** | FastAPI + auth + rate limit + xử lý lỗi — JD nào cũng có |
| **DB thật** | mọi thứ đang là jsonl / in-memory. Chưa động Postgres, pgvector, migration |
| **Docker + deploy thật** | chưa tự đưa cái gì lên chạy ở đâu |
| **CI** | chưa có Actions chạy test tự động |
| **Observability** | log có cấu trúc, tracing — với LLM app thì đây là bắt buộc |

### Nước đi rẻ nhất để lấp — một việc đóng bốn lỗ

> **Bọc D1 thành một API: FastAPI + Docker + Postgres + deploy một chỗ.**

Không viết dự án mới. Cùng một thứ đã có, thêm lớp vỏ — mà đóng luôn **API production
+ DB + Docker + deploy**. Làm sau khi chạy xong thí nghiệm, không phải bây giờ.

### Hai câu hỏi hỏi thêm về đúng chuyện này

**11.** *"Em tự định vị là kỹ sư ứng dụng LLM, mạnh về **đo lường và đánh giá**. Ở Việt
Nam thì đó là **ngách có người tuyển**, hay em đang tự vẽ ra một ô không ai cần?"*
→ Câu này tôi không trả lời thay được. Anh ấy đang ở trong thị trường đó.

**12.** *"Với hồ sơ như em vừa kể — mạnh đo lường, yếu deploy — anh thấy **lỗ hổng chí
mạng nhất** khi em đi phỏng vấn là gì?"*
→ Nếu anh ấy nói "deploy" thì bạn đã biết. Nếu anh ấy nói thứ khác, **đó mới là thông
tin bạn tới đây để lấy.**

---

## Phần 3 — Khi anh ấy hỏi ngược

Anh ấy **sẽ** hỏi. Dưới đây là câu trả lời **nói được thành lời**, không phải đọc.

### ⭐ Phép so sánh mở khoá cả buổi

Anh ấy là dân quant. Dùng đúng một câu này, anh ấy hiểu ngay:

> *"Giống như một signal backtest ra alpha thật, nhưng alpha đó đến từ **một ticker
> khác bị join nhầm**. Con số đúng, nguồn sai. Và mọi phép kiểm chỉ nhìn con số đều
> chấm là đạt."*

Bản OCR nếu anh ấy thiên về CV:

> *"Như model đọc hóa đơn: đọc **đúng số tiền**, nhưng lấy từ **dòng khác**."*

Đúng giá trị, sai nguồn. Đó là toàn bộ đồ án.

---

### "RAG là gì?"

> *"Model ngôn ngữ không biết dữ liệu riêng của mình và hay bịa. RAG là: trước khi trả
> lời thì **đi tìm** vài đoạn liên quan trong kho tài liệu của mình, nhét vào prompt,
> rồi bảo model chỉ được trả lời dựa trên mấy đoạn đó. Không dùng khi câu hỏi cần suy
> luận nhiều bước hoặc cần tính toán — lúc đó tìm kiếm không cứu được."*

### "Lỗi này khác hallucination chỗ nào?" ← câu quan trọng nhất

> *"Hallucination là **bịa ra nguồn không tồn tại** — cái đó dễ bắt, chỉ cần tra xem
> nguồn có thật không.*
>
> *Cái em đo thì **nguồn có thật, nội dung cũng đúng**, chỉ là **thuộc về văn bản
> khác**. Nên mọi phép kiểm hiện tại đều cho qua. Nó vừa được đặt tên tháng 7/2026 —
> gọi là **deceptive grounding**."*

### "Sao lại chọn luật Việt Nam?"

> *"Vì bẫy có sẵn trong dữ liệu, em không phải cấy vào. Luật Việt Nam viết theo khuôn:
> hầu như luật nào cũng có Điều tên **'Giải thích từ ngữ'**, **'Phạm vi điều chỉnh'**.*
>
> *Em đếm được: **196 văn bản** dùng chung tiêu đề 'Giải thích từ ngữ'. Tổng cộng
> **977 tiêu đề Điều** dùng chung, phủ **3,425 Điều** trong kho đáp án vàng.*
>
> *Nên khi hệ thống đi tìm, nó rất dễ vớ đúng nội dung nhưng sai luật."*

### "Cổng của em kiểm bằng gì?"

> *"Bốn phép kiểm, **không gọi LLM lần nào** — chỉ so chuỗi và tra bảng:*
>
> - *G1: cặp (số hiệu, Điều) được dẫn **có trong kho không** → bắt bịa*
> - *G2: đoạn trích có khớp **nguyên văn** thân Điều không → bắt dẫn đúng địa chỉ sai nội dung*
> - *G3: số hiệu được dẫn **có đúng số hiệu nêu trong câu hỏi** không → bắt **deceptive grounding**, đây là cái mới*
> - *G4: văn bản đó **còn hiệu lực** không*
>
> *Vi phạm thì từ chối, trả lý do, cho model sửa **một** lần. Lần hai vẫn sai thì ghi
> là bị chặn."*

### "Sao không dùng LLM chấm cho nhanh?"

> *"Vì đó là lấy model chấm model — nó **hỏng đúng ở chỗ mình đang muốn đo**. Câu trả
> lời deceptive grounding **đọc lên rất thuyết phục**, nên judge dễ cho qua.*
>
> *Nên em không tranh luận, em **để nó thành một arm** — Arm C. Em cho LLM-judge chấm
> lại đúng đầu ra đó rồi so xem cổng tất định bắt được nhiều hơn hay ít hơn. Đó là kết
> quả chính của em."*

### "Làm sao biết kết quả không phải may rủi?" ← anh ấy chắc chắn hỏi

> *"Em chạy arm không có cổng **ba lần**, cùng seed. Chênh lệch giữa lần cao nhất và
> thấp nhất chính là **sàn nhiễu**. Mọi ngưỡng kết luận của em là **2 lần sàn nhiễu
> đó**.*
>
> *Quan trọng là: **luật thì cố định trước, con số điền sau**. Dự án trước em đặt
> ngưỡng 10 điểm, đo ra nhiễu 10.7 — ngưỡng đó vô nghĩa ngay từ lúc viết. Lần này em
> sửa đúng chỗ đó."*

→ Đây là chỗ ăn điểm nhất với dân quant. **Nói chậm câu này.**

### "Đóng góp của em là gì?" ← hội đồng cũng hỏi

Hai cái, nói tách bạch:

> *"**Một:** em chỉ ra rằng cổng **tất định** bắt kiểu lỗi này tốt hơn LLM chấm LLM —
> và em đo cả **cái giá** của nó, tức tỉ lệ chặn nhầm câu trả lời đúng.*
>
> ***Hai:** em phát hiện một ranh giới. Kiểm quy kết chỉ **tất định được khi câu hỏi
> nêu rõ tên văn bản**. Người dùng thật hỏi kiểu 'cho vay được lấy lãi tối đa bao
> nhiêu' — không nêu luật nào cả. Lúc đó tên văn bản phải được **suy ra**, và bước suy
> ra đó **không tất định được**.*
>
> *Nên hệ thật phải tách làm hai bước và đo riêng: bước **đoán văn bản** (xác suất) và
> bước **kiểm trích dẫn** (tất định)."*

### "Sao không dùng model mạnh hơn cho hết lỗi?"

> *"Em có đăng ký sẵn thí nghiệm đó, nhưng **có điều kiện**: chỉ chạy nếu lỗi ở model
> rẻ vượt hai lần sàn nhiễu. Rồi chạy lại đúng 300 câu đó trên model mạnh hơn.*
>
> *Nếu lỗi về gần 0 thì em kết luận thẳng: **đây là vấn đề năng lực model, cổng chỉ
> còn giá trị để 'biết', không còn giá trị để 'sửa'**. Em ghi đúng như thế.*
>
> *Còn nếu không giảm thì là vấn đề cơ chế — trùng với bài gốc, họ đo được model
> fine-tune có lỗi này tới **86.7%**."*

### "Dataset ở đâu ra? Có sạch không?"

> *"Bộ UTS_VLC trên HuggingFace, giấy phép MIT, em **ghim đúng một revision** để chạy
> lại ra cùng số. Trạng thái hiệu lực đối chiếu với vbpl.vn của Bộ Tư pháp.*
>
> *306 văn bản, 18,678 Điều. Em phát hiện **316 cặp (số hiệu, Điều) bị trùng** — do
> luật sửa đổi trích nguyên văn Điều của luật khác — nên em **loại chúng khỏi đáp án
> vàng**. Bắt được cái đó ngay lần chạy đầu, trước khi tiêu một xu nào."*

### "Đo bằng chỉ số gì?"

> - *DG — dẫn sai văn bản nhưng tiêu đề Điều khớp (lỗi chính em đo)*
> - *FAB — trích dẫn không tồn tại*
> - *CIT — đúng cả số hiệu lẫn số Điều*
> - *R@5 — đoạn đúng có nằm trong 5 kết quả tìm được không*
> - *FB — **chặn nhầm**: câu đúng mà cổng từ chối*
>
> *R@5 để **tách nguyên nhân**: phân biệt lỗi do tìm không ra với lỗi do quy kết sai.
> FB để đo **cái giá** của cổng — nêu lợi mà giấu hại là gian lận."*

### "Hạn chế?" ← nói trước, đừng để bị moi

> *"Kho chỉ có **Luật và Bộ luật, không có Nghị định, Thông tư** — đúng mấy tầng doanh
> nghiệp nhỏ hay nhầm nhất.*
>
> *Câu hỏi Tầng 1 **nêu thẳng số hiệu**, tức là **điều kiện dễ nhất có thể** — nên nếu
> lỗi vẫn xảy ra thì bằng chứng càng mạnh.*
>
> *Và bài toán của em **dễ hơn bài gốc**: số hiệu luật là định danh chuẩn, còn tên
> thuốc thì có đồng nghĩa và tên thương mại. Nhưng đó chính là phát hiện thứ hai — cái
> khó nằm ở **bước đoán thực thể**, không ở bước kiểm."*

### "Sao lại quan trọng?"

> *"**Luật 134/2025/QH15 về AI, hiệu lực 01/03/2026**, buộc hệ AI rủi ro cao phải
> **đánh giá sự phù hợp**. Ở đó câu 'model của tôi tốt' không phải bằng chứng — phải
> có **con số đo được kèm phương pháp lặp lại được**. Đó là thứ em đang dựng."*

---

## Phần 4 — Kiến thức nền, phòng khi bị quay

Mỗi khái niệm 3 câu: **không có nó thì sao — nó giải quyết thế nào — khi nào đừng dùng.**

| | |
|---|---|
| **Embedding** | Máy không so được nghĩa của hai câu viết khác chữ. Embedding biến câu thành vector, câu gần nghĩa thì vector gần nhau. **Đừng dùng cho tra khớp chính xác** — em đo được `#1234` và `#5678` giống nhau tới 0.98. |
| **BM25 / keyword** | Embedding trượt ở từ hiếm, mã số, tên riêng. BM25 đếm từ chung, từ càng hiếm càng nặng điểm. Đừng dùng một mình khi người hỏi diễn đạt khác hẳn từ trong tài liệu. |
| **Hybrid search** | Hai cách trên hỏng ở hai chỗ khác nhau. Chạy cả hai rồi trộn điểm. Đừng dùng khi chưa đo — trộn mà không đo thì không biết có hơn gì không. |
| **Recall@k** | Model trả lời sai nhưng không biết sai vì tìm sai hay vì đọc sai. Recall@k hỏi: đoạn đúng có nằm trong k kết quả đầu không. Nó **không** nói câu trả lời đúng hay sai. |
| **LLM-as-judge** | Chấm tay quá chậm. Dùng một LLM chấm đầu ra của LLM khác. **Đừng dùng khi lỗi cần bắt là lỗi "nghe rất hợp lý"** — judge hỏng đúng ở đó. |
| **Đăng ký trước** | Chạy xong mới chọn ngưỡng thì bao giờ cũng ra kết quả đẹp. Ghi giả thuyết + ngưỡng vào git **trước** khi chạy. Đừng dùng khi đang thăm dò — lúc đó cứ khám phá, nhưng phải gọi đúng tên là thăm dò. |
| **Sàn nhiễu** | Chạy lại cùng cấu hình vẫn ra số khác nhau. Chạy nhiều lần, lấy khoảng dao động làm sàn; chênh lệch nhỏ hơn sàn thì **không phải phát hiện**. |
| **Tất định vs xác suất** | `grep` tìm thấy hoặc không — chạy lại luôn giống. Truy hồi và LLM thì lần nào cũng có thể khác. Chỗ nào **cần trả lời được vì sao**, dùng tất định. |

---

## Phần 5 — Ba điều lúc ngồi trong phòng

1. **Ghi âm** (xin phép trước). Bạn hay quên — đừng tin trí nhớ.
2. **Câu 7 là câu đắt nhất.** Đừng phòng thủ, đừng đỡ lời.
3. **Hỏi ít mà đào sâu > chạy hết 10 câu.** Câu nào mở ra chuyện hay thì ở lại đó.
