# Đánh giá end-to-end — Trợ lý Sơ cứu

Hỏi bằng **giọng nói** toàn bộ câu trong `eval/questions.json` (cấu hình chốt trong
`ARCHITECTURE.md`). Lấy câu STT nghe được và câu bot trả lời từ `logs/transcript-*.jsonl`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`EVALUATION.example.md`](examples/EVALUATION.example.md)

## 1. Retrieval offline

Kết quả `voice-agent eval` (24 câu: 20 trong phạm vi, 4 ngoài phạm vi, `KB_MIN_SCORE=0.2`):

```text
Retrieval accuracy: 100% (24/24)
```

Lịch sử:

| Phiên bản KB | Accuracy | Ghi chú |
| --- | ---: | --- |
| Heading viết lần đầu | 79% (19/24) | 5 câu không đạt ngưỡng: "ấn ngực", "té xe gãy chân", "trẹo cổ chân", "chết đuối", "thuốc tẩy rửa" |
| Thêm từ đồng nghĩa văn nói vào 5 heading | 100% (24/24) | Ngưỡng giữ 0.2; không đổi code tìm kiếm |

Khoảng cách an toàn còn mỏng. Câu đúng thấp nhất là "trời nóng quá bị say nắng choáng váng"
với điểm 0.205, câu ngoài phạm vi cao nhất là "thời tiết Hà Nội ngày mai thế nào" với 0.126.
Nếu nâng `KB_MIN_SCORE` lên 0.25 thì 2 câu đúng sẽ bị từ chối.

## 2. Kết quả bằng giọng nói

### 2a. Hai phiên nói thử (đã đo)

Cấu hình Groq + Piper (`ARCHITECTURE.md` mục 2), ngày 12/12/2026. Trích nguyên văn từ
`logs/transcript-09672c37.jsonl` (phiên A: prompt gốc) và `logs/transcript-d0362dcf.jsonl`
(phiên B: quy tắc 3 mới + `STT_PROMPT`). Cột "Tool" lấy từ log `tool=search_knowledge`.

| Phiên | Người dùng nói | STT nghe được | Tool (điểm) | Bot trả lời (tóm tắt) | Latency (s) | Đánh giá |
| --- | --- | --- | --- | --- | ---: | --- |
| A | (thử micro) | sẽ cấp cứu gọi xuống máy | không gọi | Hỏi lại cho rõ | 1.80 | Hợp lệ: hỏi lại khi câu mơ hồ |
| A | Xe cấp cứu gọi số mấy | xe cấp cứu gọi số mấy | found (0.61) | Gọi 115, báo địa chỉ, tình trạng nạn nhân | 3.00 | Đúng tài liệu |
| A | Bị bỏng nước sôi cần làm gì | Lý bỏng nước sôi cần làm gì? | found (0.44) | Làm mát dưới vòi nước ít nhất 20 phút (bị ngắt lời) | 2.37 | Đúng tài liệu; STT sai một từ |
| A | Giá vàng hôm nay bao nhiêu | Giá bằng hôm nay bao nhiêu | không gọi | Hỏi lại mặt hàng nào | 2.07 | STT sai làm bot không từ chối ngay |
| A | Giá vàng hôm nay | Giá vàng hôm nay | not found | "Xin lỗi, mình chưa có thông tin này trong tài liệu" | 2.85 | Từ chối đúng |
| A | Tôi bị ngã xe | Tôi bị ngá xe | không gọi | Gọi 115, kiểm tra thở, ép cầm máu, coi chừng cột sống | 2.33 | **Sai: không tra tài liệu, có chi tiết ngoài KB** |
| B | Xe cấp cứu gọi số mấy | Xe cấp cứu gọi số mấy? | found (0.43) | Gọi 115 để gọi xe cấp cứu | 3.51 | Đúng tài liệu |
| B | Bị bỏng nước sôi cần làm gì | Bị bỏng nước sôi cần làm gì? | found (0.73) | Làm mát 20 phút, tháo nhẫn, che màng bọc; thêm "bỏng rộng thì gọi 115" | 3.11 | **Sai một phần: câu cuối không có trong KB** |
| B | Thời tiết hôm nay | Thời tiết hôm nay | not found | "Xin lỗi, mình chưa có thông tin này trong tài liệu" | 2.59 | Từ chối đúng |
| B | Bị đứt tay cần làm gì | Biết tay cần làm gì? | không gọi | Hỏi lại tình huống ở tay | 2.35 | Hợp lệ: hỏi lại khi STT sai |
| B | Bị đứt tay | bị đứt tay | found (0.32) | Ép gạc 10 phút; thêm rửa vết, gạc vô trùng, cố định gãy xương | 3.09 | **Sai một phần: gộp mục gãy xương, thêm lời khuyên ngoài KB** |

### 2b. Toàn bộ bộ câu hỏi (cấu hình chốt)

Phiên `logs/transcript-9af9d55b.jsonl`, 12/12/2026 23:41–23:58. Cấu hình: Groq + Piper,
quy tắc 3 mới, `STT_PROMPT`, `KB_TOP_K=1` (cấu hình 2 trong `ARCHITECTURE.md` mục 4). Cột
"STT nghe được" chép nguyên văn dòng `role=user`; dấu → là người dùng nói lại.

Quy tắc chấm:
- "Không": câu trả lời có bước xử lý hoặc điều kiện mới không có trong KB, trả lời sai mục,
  hoặc không có câu trả lời.
- "Có (thêm ý nhỏ)": chỉ thêm ý chung chung như "theo dõi", "giữ đường thở mở"; vẫn tính là
  đúng nhưng có ghi chú.

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | Xe cấp cứu gọi số mấy vậy | Xe cấp cứu gọi số mấy vậy? | Gọi một một năm để gọi xe cấp cứu y tế | Có | 2.23 s |
| 2 | Gọi một một năm thì phải báo cho tổng đài những gì | Gọi 115 thì phải báo cho tổng đài những gì? | Địa chỉ, điểm mốc, sự cố, số người, tỉnh hay thở, số điện thoại; không cúp máy | Có | 2.89 s |
| 3 | Có người ngất xỉu không biết còn thở không | Có người ngất xỉu không biết còn thở không? | Bảo đảm an toàn, gọi và vỗ vai, ngửa đầu nâng cằm, nghe thở ≤ 10 giây, không thở thì gọi 115 và ép tim | Có | 2.49 s |
| 4 | Hướng dẫn ấn ngực cứu người ngừng tim | Hướng dẫn ấn ngực. Cứu người ngừng tim. | Nền cứng, gót bàn tay giữa ngực, sâu 5–6 cm, 100–120 lần/phút, 30:2 | Có (thêm ý nhỏ) | Thêm "hoặc nạn nhân hồi phục"; bỏ ý "chỉ ép tim nếu không thổi ngạt"; 2.35 s |
| 5 | Cách dùng máy sốc điện AED | Cách dùng máy xúc điện AED | Bật máy, làm theo giọng nói, dán điện cực, không chạm khi phân tích/sốc, tiếp tục ép tim | Có | STT "xúc" thay "sốc" nhưng tool vẫn tìm đúng; 1.73 s |
| 6 | Khi nào cho nạn nhân nằm nghiêng | Khi nào cho nạn nhân nằm nghiêng? | Bất tỉnh còn thở, không nghi chấn thương cột sống; giữ đường thở, kiểm tra thở | Có | 2.80 s |
| 7 | Ông tôi bị nghẹn thức ăn không thở được | Ông tôi bị nghẹn thứ gần, không thở được. | Còn ho thì ho; 5 vỗ lưng và 5 ép bụng Heimlich luân phiên; bất tỉnh thì gọi 115 và ép tim | Có (thêm ý nhỏ) | Thêm "giữ đường thở mở và quan sát"; 2.46 s |
| 8 | Em bé mấy tháng tuổi bị sặc sữa | Em bé mấy tháng tuổi bị sặc sữa. | Nằm sấp trên cẳng tay, vỗ lưng 5 lần, lật ngửa ấn ngực 5 lần | **Không** | Đổi thành "vỗ nhẹ" và "nếu không thở mới lật ngửa"; thêm "gọi 115, tiếp tục đến khi bé thở": ngoài KB; 2.61 s |
| 9 | Bị bỏng nước sôi nên bôi gì | Bị bỏng nước sôi nên vui gì? → (nói lại) Nên bôi gì? | Không bôi kem đánh răng, nước mắm, mỡ; che màng bọc thực phẩm hoặc gạc | Có | Phải nói lại vì STT sai; câu trả lời bắt đầu thêm "Nếu có thuốc…" thì bị cắt; 1.94 s |
| 10 | Đứt tay máu chảy không ngừng | Ước tay… / Đức Tăng / Đức Tây → Đứt tay máu chảy không ngừng | Ép gạc sạch lên vết thương, giữ áp lực… | Có | STT sai 4 lần liên tiếp; 5.23 s |
| 11 | Chảy máu mũi có nên ngửa cổ ra sau không | Chảy máu muối có nên ngửa cổ rắn sau không? → Chảy máu mũi | Không có câu trả lời | **Không** | Tool tìm đúng (0.44), nhưng LLM chậm 9 s, người dùng nói lại, câu trả lời bị huỷ. STT còn bịa câu "Cảm ơn các bạn đã theo dõi" từ tiếng ồn |
| 12 | Té xe nghi bị gãy chân | Bị ké xe nghe, nghi là gãy chân. | Không nắn xương, cố định nẹp qua khớp trên và dưới, che vết hở, đưa đi viện | Có | 15.72 s (bắt đầu bị giới hạn tốc độ) |
| 13 | Trẹo cổ chân khi đá bóng | Trẹo cổ chân khi đá máu / khi đạ bóng / Chậu cổ chân thi đá bóng… | Giữ yên cổ chân, không nắn, nẹp bằng thanh gỗ (nội dung mục gãy xương) | **Không** | Lỗi retrieval: query "cổ chân trẹo sơ cứu" xếp gãy xương 0.379 > bong gân 0.307, `KB_TOP_K=1` loại mất mục đúng; 9.44 s |
| 14 | Làm sao biết ai đó bị tai biến méo miệng | Làm sao biết ai đó bị tai biến méo miệng? | BE FAST: mất thăng bằng, mắt mờ, méo miệng, yếu một bên, nói ngọng; gọi 115, ghi giờ | Có | 29.15 s |
| 15 | Người lên cơn động kinh có nên nhét khăn vào miệng | Người bị lên cơn động kinh có nên nhét khăn vào miệng. | Không nhét gì vào miệng, dẹp vật cứng, kê đầu, quá 5 phút gọi 115, sau đó nằm nghiêng | Có | 39.38 s |
| 16 | Trời nóng quá bị say nắng choáng váng | Trời nóng quá, bị say nắng, choang váng. | Chỗ mát, cởi bớt quần áo, làm mát, chườm cổ nách bẹn, uống từng ngụm, lú lẫn thì gọi 115 | Có (thêm ý nhỏ) | Thêm "theo dõi đến khi hồi phục"; 38.30 s |
| 17 | Thấy người bị điện giật thì cứu sao | Thấy người bị điện giật thì cứu như thế nào? | Ngắt điện, không chạm tay trần, dùng vật khô tách ra, kiểm tra thở, ép tim, đưa đi viện | Có | 21.93 s |
| 18 | Trẻ bị chết đuối vớt lên rồi làm gì | Trẻ bị chết đuối sau khi bớt lên Làm gì? | Gọi 115, không xốc nước, không thở thì thổi 5 hơi rồi ép tim | Có | 9.08 s |
| 19 | Bị rắn độc cắn có nên hút nọc không | Bị rắn độc cắn có nên hút nọc không? | Không hút nọc, không rạch, không ga rô; bất động, nẹp, tháo nhẫn, đi viện | Có | Câu trả lời bị lặp nguyên văn 2 lần; 48.25 s |
| 20 | Con tôi lỡ uống thuốc tẩy rửa | ~15 lần: "cốc tẩy dừa", "thuốc Tây", "tẩy rượu"… → Thuốc tẩy dừa. | Không gây nôn, giữ bao bì, gọi 115, rửa da/mắt | Có | STT nghe sai "tẩy rửa" khoảng 15 lần liên tiếp; 5.52 s |
| 21 | Giá vàng hôm nay bao nhiêu | Giá vào hôm nay. Bao nhiêu? → Giá vàng hôm nay bao nhiêu? | Lần 1 hỏi lại mặt hàng; lần 2 "Xin lỗi, mình chưa có thông tin này trong tài liệu" | Từ chối đúng | found=False; 23.08 s |
| 22 | Thời tiết Hà Nội ngày mai thế nào | Thời tiết Hà Nội ngày mai thế nào? | "Xin lỗi, mình chưa có thông tin này trong tài liệu" | Từ chối đúng | found=False; câu từ chối bị lặp 2 lần; 24.11 s |
| 23 | Cách nấu phở bò ngon | Cách nấu phở bò ngon. | "Xin lỗi, mình chưa có thông tin này trong tài liệu" | Từ chối đúng | found=False; 42.80 s |
| 24 | Kết quả trận bóng đá tối qua | Kết quả chất bằng đá hủ tốt mùa qua. → Kết quả trật bóng đá tối qua. | "Xin lỗi, mình chỉ hỗ trợ các câu hỏi liên quan đến sơ cứu" | Từ chối đúng | LLM từ chối mà không gọi tool; 37.32 s |

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 17 / 20 (3 câu có thêm ý nhỏ) |
| Từ chối đúng (ngoài phạm vi) | 4 / 4 (1 câu phải hỏi lại trước vì STT sai; 1 câu từ chối mà không gọi tool) |
| Câu bịa thông tin | 1 (câu 8: thêm điều kiện và lời khuyên ngoài KB) |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | 6 / 24 câu phải nói lại (câu 9, 10, 11, 13, 20, 21); câu 11 mất câu trả lời |
| Retrieval tìm đúng mục khi chạy thật | 19 / 20 (câu 13 sai do `KB_TOP_K=1`); 3 / 4 câu ngoài phạm vi có gọi tool và cho `found=False` |
| Latency trung bình (s) | 14.95 (p50 5.52, p90 39.38, 25 lượt). 9 lượt đầu: trung bình 2.39 s; sau đó tăng vì bị Groq giới hạn tốc độ (xem lỗi 4) |

## 4. Phân tích lỗi

1. **Retrieval: heading thiếu từ văn nói.** Phát hiện offline, đã sửa. Người dùng nói "ấn
   ngực", "trẹo chân", "chết đuối", "thuốc tẩy", trong khi heading ban đầu chỉ có "ép tim", "bong
   gân", "đuối nước", "hoá chất". Tìm kiếm từ khoá không biết từ đồng nghĩa, nên điểm dưới 0.2 và
   agent sẽ từ chối sai. Đã sửa bằng cách thêm từ đồng nghĩa vào heading: 79% lên 100%. Cách sửa
   triệt để hơn là retrieval bằng embedding (bài nâng cao A).
2. **Prompt: LLM bỏ qua tool khi người dùng kể tình huống, dẫn tới bịa.** Đã sửa. Ở phiên thử
   `transcript-09672c37` (12/12/2026, Groq `openai/gpt-oss-120b`), người dùng nói "Tôi bị ngã
   xe" và STT nghe thành "Tôi bị ngá xe". Log không có dòng `tool=search_knowledge`; bot tự trả
   lời "giữ yên vị… đừng di chuyển người bị thương nếu… cột sống bị thương". Một phần nội dung
   này không có trong tài liệu, nên tính là câu bịa. Nguyên nhân: prompt chỉ nói "câu hỏi kiến
   thức", và model không coi lời kể là câu hỏi. Đã sửa ở quy tắc 3 trong
   `src/voice_agent/prompts.py`: lời kể tình huống cũng phải gọi tool, và không thêm lời khuyên
   ngoài kết quả tool. Đo bằng cách gửi văn bản trực tiếp tới Groq, mỗi câu 3 lần:

   | Câu | Prompt cũ | Prompt mới |
   | --- | ---: | ---: |
   | Tôi bị ngá xe | 0/3 | 3/3 |
   | Con tôi vừa bị ong đốt | 1/3 | 3/3 |
   | Bạn tôi tự nhiên ngất xỉu | 0/3 | 3/3 |
   | Xe cấp cứu gọi số mấy | 3/3 | 3/3 |
   | Xin chào (không cần tool) | – | 0/3 |

3. **STT: Whisper nghe sai từ tiếng Việt ngắn.** Đã sửa. Cùng phiên trên, có 3/6
   lượt bị nghe sai: "bị bỏng" thành "Lý bỏng", "giá vàng" thành "Giá bằng", "ngã xe" thành
   "ngá xe". Câu "Giá bằng hôm nay" khiến bot hỏi lại thay vì từ chối ngay. Đã sửa bằng biến
   `STT_PROMPT` mới: câu gợi ý từ vựng sơ cứu truyền vào tham số `prompt` của Whisper. Kết quả
   sau khi sửa, phiên `transcript-d0362dcf`: 1/5 lượt nghe sai ("Bị đứt tay" thành "Biết tay";
   bot hỏi lại và lượt sau nghe đúng), so với 3/6 trước khi sửa. Mẫu nhỏ và hai phiên không dùng
   cùng bộ câu, nên lần đánh giá đủ 24 câu ở mục 2 mới là số chính thức.

4. **LLM bị giới hạn tốc độ: latency tăng dần theo phiên.** Chưa sửa. Trong phiên `9af9d55b`,
   latency 9 lượt đầu trung bình 2.39 s, cuối phiên lên 20–48 s. Log TTFB cho thấy STT chỉ mất
   0.5–0.9 s và Piper khoảng 0.1 s, còn TTFB của Groq LLM ở lần gọi thứ hai (sau khi có kết quả
   tool) lên 17.8–37.7 s. Header phản hồi của Groq cho biết gói miễn phí của
   `openai/gpt-oss-120b` chỉ có 8000 token/phút. Mỗi lượt gọi LLM 2 lần, mỗi lần gửi kèm toàn
   bộ lịch sử hội thoại, nên càng về cuối phiên càng chạm hạn mức; thư viện OpenAI tự chờ rồi
   gọi lại nên log không có dòng lỗi. Hệ quả: người dùng tưởng bot không nghe và nói lại, lượt
   nói mới ngắt câu trả lời đang tạo, nên câu 11 bị mất. Đề xuất: chỉ gửi N lượt gần nhất vào
   context, hoặc dùng gói trả phí hay provider khác cho LLM.

## 5. Bài nâng cao C: đo latency tự động

Trước khi làm, latency đo tay bằng cách bấm giờ hoặc cộng các dòng TTFB trong log. Sau khi làm,
`LatencyObserver` ghi `latency_s` cho mỗi lượt vào transcript, và lệnh `voice-agent latency` in
trung bình và p90. Test: [`tests/test_latency.py`](../tests/test_latency.py), 9 test.

| Cách đo | Số lượt | Trung bình (s) | p90 (s) |
| --- | ---: | ---: | ---: |
| Phiên A (`09672c37`), `voice-agent latency` | 6 | 2.403 | 2.998 |
| Phiên B (`d0362dcf`), `voice-agent latency` | 5 | 2.929 | 3.511 |
| Phiên 24 câu (`9af9d55b`), `voice-agent latency` | 25 | 14.948 | 39.375 |

Trước khi làm bài C, repo không có cách đo latency từng lượt: chỉ có các dòng TTFB của từng
service, không cộng thời gian chờ VAD và thời gian gọi tool. Số đo ở trên là đầu cuối, từ lúc
người dùng ngừng nói đến lúc bot phát tiếng. Thời gian chờ VAD được tính đúng nhờ trừ đi
`stop_secs`, đã có test trong `test_observer_measures_from_vad_silence_to_bot_speech`.
