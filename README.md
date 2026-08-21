# vi-legal-grounding

Đo **deceptive grounding** — câu trả lời dẫn nguồn có thật, đúng nội dung, nhưng
**thuộc về văn bản khác** — trên hỏi–đáp văn bản pháp luật Việt Nam, rồi chặn nó
bằng một cổng kiểm tất định không gọi LLM.

Thí nghiệm được **đăng ký trước**: giả thuyết, ngưỡng bác bỏ và cách sinh dữ liệu
nằm trong [`PROTOCOL.md`](PROTOCOL.md), commit trước trial đầu tiên.

## Trạng thái

| | |
|---|---|
| Protocol đăng ký | ✅ |
| Ngữ liệu dựng & kiểm | ✅ 18,678 điều luật / 306 văn bản |
| Bộ câu hỏi | ✅ 300 câu, 3 tầng va chạm |
| Truy hồi + sinh | ⬜ chưa viết |
| Trial | ⬜ **chưa chạy** |

## Dựng lại ngữ liệu

```powershell
E:\venvs\ai-code-auditor\Scripts\Activate.ps1
python build_corpus.py --selfcheck   # kiểm, không ghi file, không tốn tiền
python build_corpus.py               # ghi data/corpus.jsonl + data/questions.jsonl
```

Nguồn ghim theo revision nên chạy lại bao giờ cũng ra đúng bộ dữ liệu này:
[`undertheseanlp/UTS_VLC`](https://huggingface.co/datasets/undertheseanlp/UTS_VLC)
`@ decbf8d7`, giấy phép MIT, đối chiếu với `vbpl.vn` (Bộ Tư pháp).

`data/` không vào git — dựng lại từ script, không phải chép qua repo.

## Vì sao bài toán này

[*Deceptive Grounding*](https://arxiv.org/abs/2607.09349) (7/2026) cho thấy một câu
trả lời có thể **qua sạch mọi phép kiểm tự động** — không hallucination, faithfulness
gần tuyệt đối, trích dẫn có thật — mà vẫn dẫn bằng chứng của thực thể khác. Cách chữa
họ đề xuất đạt precision 97%, kèm nhận định *"no existing framework implements it"*.

Luật Việt Nam là môi trường sinh lỗi đó **một cách tự nhiên**: tiêu đề
`"giải thích từ ngữ"` xuất hiện ở **196 văn bản**, `"phạm vi điều chỉnh"` ở 164.
Không cần cấy lỗi — bẫy có sẵn.

Kế thừa kỷ luật đo từ [`ai-code-auditor`](../ai-code-auditor): đăng ký trước, sàn
nhiễu, cổng tất định thay cho LLM chấm LLM.
