# Voice Agent Architecture Record — Trợ lý Sơ cứu

Team cập nhật tài liệu này cùng source. Ghi quyết định kiểm chứng được (số liệu, file, lệnh),
không ghi API key. `voice-agent submission-check` fail nếu còn chữ `TODO`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`ARCHITECTURE.example.md`](docs/examples/ARCHITECTURE.example.md)

## 1. System overview

```mermaid
flowchart LR
    MIC(["🎙️ Mic trình duyệt"]) -->|WebRTC| IN["transport.input<br/>SmallWebRTC"]
    IN --> STT["STT Groq<br/>whisper-large-v3"]
    STT --> UA["user aggregator<br/>Silero VAD + smart-turn"]
    UA --> LLM["LLM Groq<br/>openai/gpt-oss-120b"]
    LLM <-->|"search_knowledge"| KB[("knowledge/faq.md<br/>20 mục")]
    LLM --> TTS["TTS Piper (offline)<br/>vi_VN-vais1000-medium"]
    TTS --> OUT["transport.output"] -->|WebRTC| SPK(["🔊 Loa"])
    OUT --> AA["assistant aggregator"]
    UA -.->|"lượt user"| LOG[("logs/transcript-*.jsonl")]
    AA -.->|"lượt bot + interrupted"| LOG
    OBS["LatencyObserver"] -.->|"latency_s mỗi lượt"| LOG
```

Pipeline nằm trong [`src/voice_agent/bot.py`](src/voice_agent/bot.py). Âm thanh vào qua
SmallWebRTC (`localhost:7860/client`). VAD nằm trong user aggregator và quyết định khi nào lượt
người dùng kết thúc. LLM bắt buộc gọi tool `search_knowledge` trước khi trả lời câu hỏi kiến
thức. Transcript ghi ra JSONL gồm lượt user, lượt bot (có cờ `interrupted`), và một dòng
`latency` cho mỗi lượt. Dòng latency do `LatencyObserver` ghi
([`src/voice_agent/latency.py`](src/voice_agent/latency.py), bài nâng cao C).

**Domain:** hướng dẫn **sơ cứu ban đầu** cho người không chuyên. Nội dung tổng hợp từ hướng
dẫn của Hội Chữ thập đỏ Việt Nam và khuyến cáo hồi sinh tim phổi của AHA/ERC.

**Người dùng mục tiêu:** sinh viên, người thân trong gia đình, người đi đường. Đây là những
người gặp tình huống khẩn cấp và cần biết **việc phải làm ngay** trong lúc chờ xe cấp cứu. Giọng
nói giúp họ hỏi khi tay đang bận.

**Phạm vi:** số điện thoại khẩn cấp và cách gọi cấp cứu, kiểm tra hơi thở, ép tim CPR, máy AED,
tư thế nằm nghiêng an toàn, hóc dị vật (người lớn và trẻ dưới một tuổi), bỏng, chảy máu, chảy
máu cam, gãy xương, bong gân, đột quỵ, co giật, say nắng, điện giật, đuối nước, rắn cắn, ngộ độc
hoá chất. Agent **không** chẩn đoán bệnh, không kê thuốc hay liều thuốc, và không trả lời ngoài
20 mục này.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Groq `whisper-large-v3` | `AGENT_LANGUAGE=vi` | Whisper đa ngôn ngữ có tiếng Việt, gói miễn phí của Groq; chọn bản large-v3 thay vì turbo vì chính xác hơn với ngôn ngữ khác tiếng Anh |
| LLM | Groq `openai/gpt-oss-120b` | `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=300` | Hỗ trợ function calling, suy luận nhanh trên Groq, miễn phí; temperature thấp để bám tài liệu, tránh "sáng tác" hướng dẫn y tế |
| TTS | Piper, giọng `vi_VN-vais1000-medium`, chạy offline | `TTS_SPEED=1.0` (đổi thành `length_scale = 1 / speed`) | Không cần key, không tốn tiền, không phụ thuộc mạng; trên máy đo được 4,4 giây âm thanh tổng hợp trong 0,26 giây. Giọng kém tự nhiên hơn TTS đám mây. Số điện thoại viết thành chữ ("một một năm") để đọc chính xác |
| VAD / turn-taking | Silero VAD + smart-turn (Pipecat) | `VAD_STOP_SECS=0.2`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Cho phép ngắt lời: người dùng đang hoảng thường chen ngang để hỏi bước tiếp theo |
| Knowledge base | 20 mục, [`knowledge/faq.md`](knowledge/faq.md), nguồn Hội Chữ thập đỏ VN, AHA/ERC | `KB_TOP_K=1`, `KB_MIN_SCORE=0.2` | Ở 0.2, câu đúng thấp nhất được 0.20–0.21, câu ngoài phạm vi cao nhất 0.13; retrieval offline đạt 24/24 |

Heading trong KB chứa từ đồng nghĩa người dùng hay nói, ví dụ "ép tim ấn ngực", "trẹo chân",
"chết đuối", "thuốc tẩy rửa". Lần viết đầu chỉ đạt 19/24 (79%) vì heading thiếu các từ này.

## 3. Grounding và an toàn

- **System prompt** ([`src/voice_agent/prompts.py`](src/voice_agent/prompts.py)):
  - với mọi câu hỏi kiến thức, LLM **phải** gọi `search_knowledge` trước khi trả lời, và chỉ dùng nội dung tool trả về;
  - trả lời tối đa 3 câu ngắn, không markdown, không emoji, không gạch đầu dòng, vì câu trả lời được đọc thành tiếng;
  - câu mơ hồ hoặc nghe không rõ thì hỏi lại một câu ngắn.
- **Persona** (`AGENT_PERSONA` trong `.env`): bình tĩnh, nói từng bước, ưu tiên việc cần làm ngay, nhắc gọi 115 khi nguy hiểm. Persona không chứa kiến thức y tế; mọi kiến thức nằm trong `knowledge/`.
- **Khi `found=false`:** tool không trả về dữ liệu nào, nên LLM không có gì để dựa vào. Prompt buộc LLM nói "Xin lỗi, mình chưa có thông tin này trong tài liệu." rồi gợi ý chủ đề khác. `KB_MIN_SCORE=0.2` loại các kết quả khớp yếu.
- **Chống trả lời ngoài tài liệu:**
  - temperature 0.3;
  - tool trả về câu trả lời nguyên văn trong KB;
  - bộ eval có 4 câu ngoài phạm vi (giá vàng, thời tiết, nấu ăn, bóng đá), cả 4 đều `found=false`. Đây là điều kiện cần nhưng chưa đủ; kết quả thực tế bằng giọng nói ghi ở [`docs/EVALUATION.md`](docs/EVALUATION.md).
- **Không ghi vào log:** audio, API key. Transcript chỉ lưu văn bản. Khi trích transcript vào `EVALUATION.md` phải xoá tên người và địa chỉ thật nếu có. `logs/*` nằm trong `.gitignore`.

## 4. Thí nghiệm tuning

Latency được đo **tự động** bằng `LatencyObserver`:
- mốc bắt đầu là lúc người dùng thực sự ngừng nói, tức thời điểm VAD kết luận trừ đi `stop_secs`;
- mốc kết thúc là `BotStartedSpeakingFrame`.

Mỗi lượt ghi một dòng vào transcript. Chạy `voice-agent latency logs/transcript-<session>.jsonl`
để in trung bình và p90. Baseline là cấu hình Groq + Piper với `VAD_STOP_SECS=0.2`, `KB_TOP_K=3`,
prompt gốc. Không đo được cấu hình OpenAI trong `.env.example` vì tài khoản hết credit
(xem mục 5).

Cách tính các cột:
- "Đúng / tổng": chỉ tính câu kiến thức và câu ngoài phạm vi. Câu trả lời có thêm thông tin
  không có trong KB bị tính là sai. Lượt bot hỏi lại vì STT nghe sai thì không tính.
- "Bị cắt lời": số lần một câu người dùng bị tách thành hai lượt trong transcript.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline, phiên `09672c37`, 6 lượt | 2.40 (p90 3.00) | 0 | 3 / 4 | Câu "tôi bị ngã xe" không gọi tool, LLM tự trả lời có chi tiết ngoài tài liệu. STT nghe sai 3/6 lượt |
| 1 | Quy tắc 3 mới trong prompt (lời kể tình huống cũng phải gọi tool) và `STT_PROMPT` từ vựng sơ cứu; phiên `d0362dcf`, 5 lượt | 2.93 (p90 3.51) | 0 | 2 / 4 | Gọi tool 4/4 câu kiến thức; STT nghe sai 1/5. Nhưng LLM gộp thêm nội dung của các mục khác trong top 3 và thêm lời khuyên ngoài KB, câu trả lời dài hơn nên latency tăng khoảng 0.5 s |
| 2 | `KB_TOP_K=1` (so với cấu hình 1); phiên `9af9d55b`, đủ 24 câu | 2.39 ở 9 lượt đầu; cả phiên 14.95 (p90 39.38) | 0 | 21 / 24 | Câu trả lời bám đúng một mục, ít gộp lan sang mục khác. Còn 1 câu thêm ý ngoài KB (câu 8). Lỗi mới: câu "trẹo cổ chân" lấy nhầm mục gãy xương, vì mục đúng chỉ đứng thứ 2. Latency về cuối phiên bị Groq giới hạn tốc độ (8000 token/phút), không phải do `KB_TOP_K` |

Lưu ý về độ tin cậy:
- Cấu hình 1 đổi hai thứ cùng lúc (prompt và `STT_PROMPT`), vì cả hai được sửa sau cùng một
  phiên lỗi.
- Hai phiên không hỏi cùng bộ câu, và số lượt còn ít.

Phép đo riêng cho prompt, gửi văn bản tới Groq, mỗi câu 3 lần, không qua giọng nói: với các câu
kể tình huống, tỉ lệ gọi tool tăng từ 1/9 lên 9/9 (chi tiết ở `docs/EVALUATION.md` mục 4).

**Kết luận: chốt cấu hình 2** (Groq + Piper, quy tắc 3 mới, `STT_PROMPT`, `KB_TOP_K=1`,
`VAD_STOP_SECS=0.2`).
- **Grounding:** đây là ưu tiên số một với nội dung y tế. Tỉ lệ câu thêm thông tin ngoài KB
  giảm từ 2/4 câu kiến thức ở cấu hình 1 xuống 1/20 ở cấu hình 2.
- **Trade-off của `KB_TOP_K=1`:** khi query do LLM viết lại hơi lệch thì mục đúng có thể đứng
  thứ 2 và bị loại (câu "trẹo cổ chân"). Hướng sửa: thêm "cổ chân" vào heading mục bong gân,
  hoặc dùng `KB_TOP_K=2` kèm quy tắc "chỉ dùng mục liên quan nhất".
- **Latency:** khi chưa bị giới hạn tốc độ, độ trễ khoảng 2.4 s (cao hơn mức tự nhiên 1 s).
  Phần lớn là 2 lần gọi LLM (chọn tool, rồi trả lời); STT khoảng 0.5–0.9 s, Piper khoảng 0.1 s.
  Không đo `VAD_STOP_SECS` khác 0.2: trong cả 3 phiên không thấy câu nào bị cắt giữa chừng do
  VAD, còn tăng `stop_secs` chỉ làm chậm thêm.
- **Hạn chế lớn nhất:** hạn mức 8000 token/phút của gói Groq miễn phí. Phiên dài hơn khoảng 10
  lượt thì latency lên 20–48 s. Cần cắt bớt lịch sử hội thoại gửi cho LLM, hoặc dùng LLM trả phí.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Tool trả về `found=false`; bot từ chối lịch sự và gợi ý hỏi chủ đề sơ cứu khác | Có: "giá vàng hôm nay" (phiên `09672c37`) và "thời tiết hôm nay" (phiên `d0362dcf`) đều cho `found=False`, bot trả lời "Xin lỗi, mình chưa có thông tin này trong tài liệu" và gợi ý hỏi về sơ cứu |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn (quy tắc 6 trong system prompt) | Có: STT nghe thành "Giá bằng hôm nay" và "Biết tay cần làm gì?", bot hỏi lại một câu ngắn, lượt sau người dùng nói lại và nghe đúng |
| Người dùng ngắt lời | `ALLOW_INTERRUPTIONS=true`: bot dừng phát ngay, lượt bot bị cắt được ghi `interrupted=true`, bot nghe câu mới | Có: phiên `09672c37`, người dùng nói chen khi bot đang trả lời câu về bỏng; lượt bot được ghi `interrupted: true`, bot dừng và trả lời câu tiếp theo |
| Provider lỗi 401/429/timeout | Phát hiện trước bằng `voice-agent check --online`; trong phiên, Pipecat ghi lỗi ra log terminal, bot không trả lời được và người dùng phải kết nối lại | Có (12/12/2026): `check --online` bắt được key sai (HTTP 401). Với tài khoản OpenAI hết credit thì `check` vẫn báo key hợp lệ, vì chỉ gọi API liệt kê model miễn phí; trong phiên, TTS báo `credit_balance_exhausted`, Pipecat thử kết nối lại 3 lần rồi đánh dấu TTS "can no longer do its job", bot im lặng, không báo gì cho người dùng. Đề xuất: bắt `ErrorFrame` để phát câu thông báo lỗi cố định |
| Người dùng im lặng lâu | Bot chờ, không tự nói; chưa làm tự động hỏi lại (bài nâng cao D) | Có: phiên `9af9d55b`, sau câu trả lời cuối (23:57:15), người dùng im lặng khoảng 93 giây đến lúc ngắt kết nối (23:58:48). Bot không nói gì, đúng như thiết kế. Lưu ý: Whisper đôi khi tự sinh chữ từ tiếng ồn (ví dụ "Cảm ơn các bạn đã theo dõi và hẹn gặp lại") |

## 6. Reproducibility

- Python 3.13.2 (venv `.venv`), `pipecat-ai[groq,piper]` 1.18.0. Windows 11.
- Model: STT Groq `whisper-large-v3`, LLM Groq `openai/gpt-oss-120b`, TTS Piper `vi_VN-vais1000-medium` (offline). Chỉ cần `GROQ_API_KEY`.
- Ban đầu dùng OpenAI cho cả ba phần, nhưng tài khoản hết credit (`credit_balance_exhausted` ở TTS), nên chuyển sang Groq + Piper.
- Máy có Avast HTTPS scanning: venv dùng `truststore` để Python tin kho chứng chỉ Windows.
- Cài đặt và chạy:
  ```powershell
  py -3.13 -m venv .venv; .\.venv\Scripts\Activate.ps1
  python -m pip install -e ".[dev]"
  voice-agent eval              # retrieval offline: 100% (24/24)
  voice-agent run               # http://localhost:7860/client
  voice-agent latency           # latency trung bình + p90 từ logs/
  ```
- Điều kiện đo latency: mạng Wi-Fi, dùng tai nghe, trình duyệt Chrome, server chạy trên cùng máy (localhost).
