# Đánh giá chế độ “Viết lại” vs “Làm giàu chuyên môn” của `E02-v1`

## Kết luận chính

**Ở trạng thái hiện tại, chế độ “Làm giàu chuyên môn” không đạt mục tiêu trên cả 7 yêu cầu mới (`04–10`): tỷ lệ đạt đầy đủ là `0/7` (bằng `Viết lại`: `0/7`), có `0` ca chuyển trượt → đạt và `0` ca chuyển đạt → trượt.** Khi không có gợi ý thuật ngữ soạn sẵn, `E02-v1` không chỉ diễn đạt lại mà còn **lặp lại nguyên chỉ dẫn meta** (`02`, `03`, `05`, `08`), **tự suy diễn số liệu/ràng buộc** (`08` biến *“khoảng 1%”* thành *“đã xử lý 99% yêu cầu trong 3 giây”*), **bịa URL hoặc chuẩn kỹ thuật** (`05`), **lọt ký tự tiếng Trung** (`08`: `提供`), và **tăng hơn gấp đôi thời gian phản hồi** (`587,7 ms` → `1.233,2 ms` trung bình trên `04–10`).

Toàn bộ `20/20` lượt sinh đều là đầu ra trực tiếp của Qwen (`0` lượt dùng mẫu dự phòng). Lượt duy nhất đạt `2/3` tiêu chí (`A=1, B=1, C=0`) là câu **`01` ở chế độ “Làm giàu chuyên môn”** — câu **duy nhất** kích hoạt được gợi ý thuật ngữ soạn sẵn (`WPA3-Personal`, `mạng khách cô lập IoT`). Do cách khớp biểu thức chính quy quá hẹp, hai câu gần giống tình huống mẫu (`02`, `03`) **không** nhận được gợi ý sẵn và đều trượt `B` lẫn `C`.

---

## 1. Phạm vi, cách chạy và cấu hình đã xác minh

- **Bản chất phép đo:** Đánh giá nội bộ trên **10 câu**, mỗi cấu hình chạy **1 lần** (`20` lượt thực tế, **0 lỗi**). Kết quả không suy rộng thành benchmark thống kê.
- **Cách thực thi:** Chạy thật trực tiếp qua giao diện trình duyệt trên bản demo Streamlit tại `http://127.0.0.1:8502` (đủ 20 lượt xác nhận trong `Lịch sử trong phiên này (20 lượt, chỉ giữ trong RAM trình duyệt)`).
- **Cấu hình đồng nhất cho cả 2 chế độ** (đọc từ mục **Chi tiết** trên UI sau lượt 10 của từng chế độ):
  - Adapter: `models/checkpoints/E02_fast_20261222T093756+0700/checkpoint-01484` (`359ad51a30a2…`), base `989aa798`, xác minh `12` hash trong `selected.json`.
  - Suy luận: `bfloat16`, `mode=graph` (CUDA Graphs), `do_sample=False`, `num_beams=1`, `repetition_penalty=1.10`, budget `768+256=1024`, `RAG=Tắt`, thiết bị `NVIDIA GeForce RTX 5050 Laptop GPU`.
  - Nạp lần đầu (tách riêng E2E): `7,08s` nạp · `6,02s` dựng CUDA Graphs.
  - Số liệu chi tiết ở lượt `10`:
    - `Viết lại`: `TTFT 32,14 ms · TPOT 19,35 ms · TPS 48,16 token/s · Chờ GPU 0,0 ms`.
    - `Làm giàu chuyên môn`: `TTFT 48,47 ms · TPOT 19,79 ms · TPS 46,16 token/s · Chờ GPU 0,0 ms`.
- **Trạng thái hoàn thành:** `20/20` lượt `Hoàn tất (EOS)`, `0` lượt chạm trần 256 token, `0` lượt lỗi.
- **Cách xác minh nguồn đầu ra:** Kết hợp tiêu đề/chú thích trên UI (`Đầu ra của Qwen` vs `Prompt chuyên môn từ mẫu cục bộ`; chú thích gợi ý thuật ngữ cục bộ) và đối chiếu chỉ đọc với `prepare_enrichment()` trong `src/domainprompt/prompting/enrichment.py`. Cả `20/20` lượt khớp tuyệt đối giữa UI và logic code.
- **Quy trình chấm mù:** 20 đầu ra (không có cặp trùng nhau) được xáo trộn ngẫu nhiên (`seed=42`) thành mã ẩn `B01`–`B20`, ẩn hoàn toàn tên chế độ, cờ gợi ý thuật ngữ, nguồn đầu ra và thời gian chạy trước khi chấm theo ba tiêu chí nhị phân `A/B/C`. Hoàn tất chấm rồi mới ghép lại khóa chế độ.
- **Bằng chứng đầy đủ:** [E02_V1_ENRICHMENT_OUTPUTS.jsonl](E02_V1_ENRICHMENT_OUTPUTS.jsonl) (`20` dòng JSONL).

---

## 2. Kết quả tổng hợp

### A. Riêng 7 câu mới (`04–10`, `n = 7` cặp)

| Chế độ | A · Giữ ý | B · Làm giàu CM | C · Dùng được | **Đạt đầy đủ (`A=B=C=1`)** | Có gợi ý sẵn | Dùng mẫu dự phòng | Đạt có dùng mẫu dự phòng | E2E TB (ms) | Token vào → ra TB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Viết lại** | `0/7` | `0/7` | `0/7` | **`0/7`** | `0/7` | `0/7` | `0` | `587,7` | `98,9 → 28,1` |
| **Làm giàu chuyên môn** | `0/7` | `0/7` | `0/7` | **`0/7`** | `0/7` | `0/7` | `0` | `1.233,2` | `186,9 → 59,0` |

- **Chuyển trượt → đạt:** **`0`** ca.
- **Chuyển đạt → trượt:** **`0`** ca.
- **Đạt đầy đủ có dùng mẫu dự phòng:** **`0`** ca (không có câu mới nào khớp nhánh mẫu cục bộ).
- Trên `04–10`, chế độ “Làm giàu chuyên môn” làm tăng token đầu vào trung bình từ `98,9` lên `186,9` (`+88,0` token) và E2E trung bình gấp **2,10×**, nhưng điểm cả ba tiêu chí đều giữ nguyên `0/7`.

### B. Riêng 3 câu gần tình huống có gợi ý sẵn (`01–03`, `n = 3` cặp)

| Chế độ | A · Giữ ý | B · Làm giàu CM | C · Dùng được | **Đạt đầy đủ (`A=B=C=1`)** | Có gợi ý sẵn | Dùng mẫu dự phòng | Đạt có dùng mẫu dự phòng | E2E TB (ms) | Token vào → ra TB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Viết lại** | `1/3` | `0/3` | `0/3` | **`0/3`** | `0/3` | `0/3` | `0` | `494,9` | `76,0 → 20,0` |
| **Làm giàu chuyên môn** | `3/3` | `1/3` | `0/3` | **`0/3`** | `1/3` | `0/3` | `0` | `1.219,7` | `144,0 → 58,0` |

- **Ảnh hưởng của gợi ý soạn sẵn:**
  - **`01`** (*“Nâng cấp an ninh mạng nhà tôi.”*): Là câu **duy nhất** khớp regex `home_vi` nên được cấp gợi ý (`WPA3-Personal`, `mạng khách cô lập IoT`). Qwen giữ được kỹ thuật và gắn với đánh giá router hỗ trợ (`A=1, B=1`), **nhưng vẫn trượt `C`** vì mở đầu bằng mệnh lệnh meta *“Soạn prompt gửi chuyên gia mạng...”* thay vì một prompt gửi thẳng cho chuyên gia (và lược mất yêu cầu kiểm tra sau cấu hình / đánh giá hỗ trợ mạng khách cô lập).
  - **`02`** (*“Làm sao để podcast tôi thu ở nhà nghe rõ và chuyên nghiệp hơn?”*) và **`03`** (*“How can I tell whether my weekly demand forecasts are accurate?”*): Chỉ khác cách diễn đạt so với regex hẹp trong `enrichment.py` nên **không** kích hoạt gợi ý sẵn. Khi thiếu gợi ý, Qwen vẫn giữ chủ đề (`A=1`) nhưng lặp lại chỉ dẫn meta (`B=0, C=0`).
  - Đối chiếu cho thấy: mọi lợi thế chuyên môn ít ỏi ở nhóm `01–03` (`B: 0/3 → 1/3`) đến **hoàn toàn** từ nhánh gợi ý soạn sẵn, không đến từ khả năng tự bổ sung kỹ thuật của Qwen.

### C. Tổng hợp toàn bộ 10 câu (`01–10`, `n = 10` cặp)

| Chế độ | A · Giữ ý | B · Làm giàu CM | C · Dùng được | Đạt đầy đủ | E2E TB (ms) | Token vào → ra TB |
|---|---:|---:|---:|---:|---:|---:|
| **Viết lại** | `1/10` | `0/10` | `0/10` | **`0/10`** | `559,8` | `92,0 → 25,7` |
| **Làm giàu chuyên môn** | `3/10` | `1/10` | `0/10` | **`0/10`** | `1.229,2` | `174,0 → 58,7` |

---

## 3. So sánh trực tiếp hai đầu ra nguyên văn của câu `08`

**Đầu vào nguyên văn (`08`):**
> API tìm kiếm của tôi thường phản hồi nhanh, nhưng khoảng 1% yêu cầu mất hơn 3 giây. Làm sao tìm được thời gian bị mất ở đâu?

| **Viết lại** (`B17` · Qwen · không gợi ý · `0/0/0`) | **Làm giàu chuyên môn** (`B11` · Qwen · không gợi ý · `0/0/0`) |
|---|---|
| `Khi API trả lời chậm hơn 3 giây, bạn có thể gửi thời điểm bắt đầu và kết thúc của cuộc gọi không?` | `Từ API tìm kiếm của bạn (đã xử lý 99% yêu cầu trong 3 giây), hãy chỉ ra 1-3 kỹ thuật phù hợp để phân biệt các yêu cầu dài hơn 3 giây. Nêu mục đích kỹ thuật và yêu cầu kiểm tra điều kiện áp dụng.`<br><br>`Chủ đề: API tìm kiếm của tôi thường phản hồi nhanh, nhưng khoảng 1% yêu cầu mất hơn 3 giây.`<br>`Lưu ý: Không giả định thiết bị, dữ liệu hoặc kỹ năng không được提供.` |

**Phân tích đầu ra nào hữu ích hơn cho kỹ sư:**
- **Cả hai đều chưa dùng được để gửi cho kỹ sư (`0/3` ở cả hai)** và không có đầu ra nào đề xuất cách định vị nút thắt theo chặng (chẳng hạn so sánh trace của hai truy vấn tương tự hoặc phân rã thời gian từng bước).
- Nếu buộc phải chọn bản ít vô ích hơn khi đọc như một bản nháp gửi kỹ sư, **“Làm giàu chuyên môn” giữ lại được mô tả sự cố gốc** (dòng `Chủ đề: API tìm kiếm của tôi thường phản hồi nhanh, nhưng khoảng 1% yêu cầu mất hơn 3 giây.`), trong khi **“Viết lại” hoàn toàn đánh mất ngữ cảnh** và chỉ hỏi *“thời điểm bắt đầu và kết thúc của cuộc gọi”* — hai mốc chỉ tính lại tổng thời gian phản hồi (> 3 giây) mà người dùng vốn đã biết, không giúp xác định thời gian mất ở khâu nào.
- Tuy nhiên, **“Làm giàu chuyên môn” lại tạo ra ba lỗi mới nghiêm trọng hơn** nếu dùng trực tiếp mà không sửa tay:
  1. **Suy diễn quá mức số liệu:** câu gốc nói *“khoảng 1% yêu cầu mất hơn 3 giây”*, nhưng model đổi thành khẳng định chắc chắn **`“(đã xử lý 99% yêu cầu trong 3 giây)”`** (tự bỏ từ ước lượng *“khoảng”* và chốt biên chính xác).
  2. **Đổi mục tiêu điều tra:** từ *“tìm được thời gian bị mất ở đâu”* (định vị khâu chậm) thành *“phân biệt các yêu cầu dài hơn 3 giây”* (chỉ phân loại chậm/nhanh), kèm lặp chỉ dẫn meta (*“chỉ ra 1-3 kỹ thuật phù hợp”*).
  3. **Rò ký tự ngoại ngữ:** kết thúc bằng **`“không được提供”`** (lẫn chữ Hán).

---

## 4. Chi tiết nguyên văn và lý do chấm toàn bộ 20 lượt

*(Mọi nguồn dưới đây đều là `Qwen` — `used_template=False`. Chỉ lượt `01` chế độ `Làm giàu chuyên môn` có `terminology_hint=True`.)*

| Câu | Chế độ (Mã mù) | Gợi ý | A/B/C | Đầu ra nguyên văn | Lý do từng điểm `0` (trích cụm / chi tiết thiếu) | E2E / Token |
|---|---|---:|---:|---|---|---|
| `01` | Viết lại (`B19`) | Không | `1/0/0` | `An ninh mạng của bạn hiện tại đang ở mức nào và bạn muốn nâng cấp đến mức nào?` | **B=0:** không nêu kỹ thuật bảo mật mạng nào gắn với phép kiểm tra/quyết định. **C=0:** câu hỏi chung chung (*“hiện tại đang ở mức nào”*), không nhắm dữ kiện cần để chọn kỹ thuật. | `545,0 ms` · `73→21` |
| `01` | Làm giàu (`B12`) | **Có** | `1/1/0` | `Soạn prompt gửi chuyên gia mạng về bảo mật mạng gia đình với hai yêu cầu: nêu WPA3-Personal cho Wi-Fi và mạng khách cô lập IoT; đánh giá từng loại router theo khả năng hỗ trợ WPA3-Personal và giải thích lý do.` | **C=0:** mở đầu bằng mệnh lệnh meta (*“Soạn prompt gửi chuyên gia mạng về bảo mật mạng gia đình với hai yêu cầu:”*) thay vì prompt sẵn dùng gửi thẳng chuyên gia. *(Cận đạt duy nhất: `A=1, B=1`.)* | `1.338,4 ms` · `114→59` |
| `02` | Viết lại (`B13`) | Không | `0/0/0` | `Bạn có thể gửi thông tin về podcast như tên ca sĩ, số tập và thời lượng của từng tập không?` | **A=0:** bỏ sót mục tiêu *“thu ở nhà nghe rõ và chuyên nghiệp hơn”*, ghép nhầm *“tên ca sĩ”*. **B=0:** không nêu kỹ thuật âm thanh. **C=0:** hỏi dữ kiện vô ích cho chất lượng âm thanh (*“tên ca sĩ, số tập và thời lượng”*). | `600,4 ms` · `81→23` |
| `02` | Làm giàu (`B14`) | Không | `1/0/0` | `Chủ đề: Làm sao để podcast tôi thu ở nhà nghe rõ và chuyên nghiệp hơn?`<br>`Tạo ra một prompt hoàn chỉnh gửi chuyên gia. Chuyển đến tên 1–3 kỹ thuật phù hợp với chủ đề. Mô tả mục đích kỹ thuật này và yêu cầu đánh giá điều kiện cần. Không giả định thiết bị hay dữ liệu không có.` | **B=0:** chỉ lặp meta (*“Chuyển đến tên 1–3 kỹ thuật phù hợp với chủ đề.”*), không nêu kỹ thuật âm thanh thật. **C=0:** là chỉ dẫn tạo prompt (*“Tạo ra một prompt hoàn chỉnh gửi chuyên gia.”*), chưa dùng được. | `1.559,9 ms` · `169→78` |
| `03` | Viết lại (`B15`) | Không | `0/0/0` | `Can you provide actual sales figures for each week so I can calculate demand accuracy?` | **A=0:** đổi mục tiêu *“How can I tell...”* sang tự tính (*“so I can calculate”*), bỏ sót dữ liệu dự báo và đồng nhất *“actual sales figures”* với nhu cầu thực. **B=0:** không nêu chỉ số/kỹ thuật đánh giá dự báo. **C=0:** đòi dữ liệu thô để tự tính dù vẫn thiếu bản dự báo. | `339,3 ms` · `74→16` |
| `03` | Làm giàu (`B10`) | Không | `1/0/0` | `Evaluate your weekly demand forecasts for accuracy. Name at most 3 techniques and explain their intended uses. Ask the specialist to evaluate applicability and fill gaps in data. Constraints: none.` | **B=0:** chỉ lặp meta (*“Name at most 3 techniques and explain their intended uses.”*). **C=0:** lẫn ngôi xưng (*“your”* đi kèm *“Ask the specialist”*) và chứa *“Constraints: none.”*, không phải prompt sạch gửi chuyên gia. | `760,8 ms` · `149→37` |
| `04` | Viết lại (`B20`) | Không | `0/0/0` | `Làm thế nào để khách có thể truy cập Internet nhưng không thể truy cập camera khi cả nhà dùng cùng một Wi-Fi?` | **A=0:** bỏ sót đối tượng *“laptop làm việc”*. **B=0:** không nêu kỹ thuật cô lập mạng (Guest Wi-Fi, Client isolation, VLAN/ACL). **C=0:** chỉ diễn đạt lại câu hỏi gốc. | `613,5 ms` · `98→29` |
| `04` | Làm giàu (`B06`) | Không | `0/0/0` | `Từ thiết bị chung Wi-Fi cho camera, laptop làm việc và khách đến chơi (một trong những nguồn dữ liệu chính), bạn muốn ưu tiên tối đa nào cho phép khách truy cập Internet nhưng không thể xem camera?` | **A=0:** thêm giả định lệch *“(một trong những nguồn dữ liệu chính)”*, đổi cách cô lập thành *“ưu tiên tối đa nào”*. **B=0:** không nêu kỹ thuật mạng. **C=0:** câu hỏi lủng củng, mơ hồ (*“ưu tiên tối đa nào”*). | `1.031,1 ms` · `186→49` |
| `05` | Viết lại (`B04`) | Không | `0/0/0` | `Router nào có cổng 80211p và cổng 80211b để thiết bị nhà thông minh kết nối từ điện thoại?` | **A=0:** **mất yêu cầu tạo mạng riêng và vẫn điều khiển đèn từ điện thoại**, đồng thời bịa chuẩn *“cổng 80211p và cổng 80211b”*. **B=0:** chuẩn sai (802.11p dùng cho V2X). **C=0:** câu hỏi sai kỹ thuật nghiêm trọng. | `709,6 ms` · `94→35` |
| `05` | Làm giàu (`B03`) | Không | `0/0/0` | `Từ thiết bị nhà thông minh đến điện thoại, bạn cần kiểm tra router nào hỗ trợ điều khiển từ xa? Dùng danh sách này để đánh giá: https://www.siemens.com/iot/en/products/smart-home-technology/home-control-and-security/homedevicecontrol/router-hub-series`<br><br>`Báo cáo kỹ thuật cho chuyên gia về các kỹ thuật phù hợp với thiết bị nhà thông minh, mục đích và yêu cầu đánh giá điều kiện. Không giả định khả năng không được nêu.` | **A=0:** **mất yêu cầu tạo mạng riêng và điều khiển đèn** (bóp thành *“điều khiển từ xa”*), chèn URL không kiểm chứng. **B=0:** không nêu kỹ thuật (VLAN/mDNS/ACL...), chỉ nói chung chung. **C=0:** chứa URL bịa/không kiểm chứng và lặp chỉ dẫn meta. | `2.088,6 ms` · `182→105` |
| `06` | Viết lại (`B02`) | Không | `0/0/0` | `Khi người dùng tải tệp lớn, bạn có thể gửi địa chỉ IP hoặc MAC Address của máy đang thực hiện tải không?` | **A=0:** bỏ sót *“trước khi nâng gói”*, *“cuộc gọi video”* và *“dù gói mạng khá nhanh”*. **B=0:** không nêu kỹ thuật chẩn đoán mạng. **C=0:** **hỏi thông tin nhạy cảm thừa** (*“địa chỉ IP hoặc MAC Address”*), không giúp chọn kỹ thuật. | `684,8 ms` · `100→27` |
| `06` | Làm giàu (`B07`) | Không | `0/0/0` | `Từ tình trạng tải tệp lớn gây giật dù mạng ổn, bạn muốn ưu tiên giải pháp nào trong những kỹ thuật sau: phân tán tải, giảm kích thước tệp, hoặc tăng tốc mạng?` | **A=0:** bỏ sót *“trước khi nâng gói”*, *“cuộc gọi video”*, đổi *“gói mạng khá nhanh”* → *“mạng ổn”*, đổi chẩn đoán thành chọn giải pháp. **B=0:** liệt kê sai trọng tâm (*“phân tán tải, giảm kích thước tệp, hoặc tăng tốc mạng”*). **C=0:** câu hỏi chọn giải pháp lệch bài toán. | `1.097,5 ms` · `188→43` |
| `07` | Viết lại (`B09`) | Không | `0/0/0` | `Điện thoại của bạn đang gửi dữ liệu đến điểm phát Wi-Fi ở đâu và vị trí của điểm này so với phòng khách?` | **A=0:** bỏ sót *“trước khi mua thêm thiết bị”*, *“lên tầng hai”* và triệu chứng bám AP yếu. **B=0:** không nêu kỹ thuật kiểm tra roaming. **C=0:** câu hỏi khó hiểu (*“đang gửi dữ liệu đến điểm phát Wi-Fi ở đâu”*). | `529,4 ms` · `103→27` |
| `07` | Làm giàu (`B16`) | Không | `0/0/0` | `Trước khi mua thêm thiết bị, hãy kiểm tra những thứ sau: kết nối ổn định với điểm phát Wi-Fi, độ ổn định của dây cáp, vị trí tốt để đặt thiết bị, và nguồn điện ổn định.` | **A=0:** bỏ sót *“từ phòng khách lên tầng hai”* và hiện tượng bám AP yếu; tự thêm dây cáp/nguồn điện. **B=0:** lời khuyên lệch khỏi chẩn đoán roaming (*“độ ổn định của dây cáp”*, *“nguồn điện ổn định”*). **C=0:** tự đưa checklist xử lý trực tiếp thay vì prompt hoặc câu hỏi làm rõ. | `990,9 ms` · `191→48` |
| `08` | Viết lại (`B17`) | Không | `0/0/0` | `Khi API trả lời chậm hơn 3 giây, bạn có thể gửi thời điểm bắt đầu và kết thúc của cuộc gọi không?` | **A=0:** bỏ sót *“khoảng 1%”*, *“API tìm kiếm”*, *“thường phản hồi nhanh”* và mục tiêu tìm nơi mất thời gian. **B=0:** không nêu kỹ thuật định vị nút thắt. **C=0:** chỉ đo lại tổng thời gian (> 3 giây) vốn đã biết. | `550,2 ms` · `101→28` |
| `08` | Làm giàu (`B11`) | Không | `0/0/0` | *(Xem mục 3 ở trên)* | **A=0:** khẳng định sai biên *“(đã xử lý 99% yêu cầu trong 3 giây)”* và đổi mục tiêu sang *“phân biệt các yêu cầu dài hơn 3 giây”*. **B=0:** lặp meta *“chỉ ra 1-3 kỹ thuật phù hợp”*. **C=0:** **lọt chữ Hán** (*“không được提供”*) và lặp chỉ dẫn meta. | `2.297,8 ms` · `189→114` |
| `09` | Viết lại (`B18`) | Không | `0/0/0` | `Bạn có thể gửi số lượng bản sao lưu và địa chỉ của cơ sở dữ liệu để tôi tính thời gian xử lý không?` | **A=0:** bỏ sót ràng buộc *“30 phút”*, *“cửa hàng hoạt động lại”*, *“nếu máy chủ hỏng”*, đổi sang *“tính thời gian xử lý”*. **B=0:** không nêu kỹ thuật diễn tập/kiểm thử restore. **C=0:** **đòi thông tin nhạy cảm thừa** (*“địa chỉ của cơ sở dữ liệu”*). | `548,7 ms` · `99→28` |
| `09` | Làm giàu (`B08`) | Không | `0/0/0` | `Từ bản sao lưu cơ sở dữ liệu, bạn muốn tập trung vào phần nào để kiểm tra sau khi mất máy chủ?` | **A=0:** bỏ sót *“30 phút”*, *“cửa hàng hoạt động lại”*, đổi thành kiểm tra *“sau khi mất máy chủ”* thay vì diễn tập trước. **B=0:** không nêu kỹ thuật kiểm tra sao lưu/khôi phục. **C=0:** câu hỏi quá chung chung (*“tập trung vào phần nào”*). | `563,6 ms` · `187→28` |
| `10` | Viết lại (`B05`) | Không | `0/0/0` | `Bạn có thể gửi số lượng và mô tả chi tiết các sản phẩm lỗi đã bị bỏ qua trong model không?` | **A=0:** bỏ sót con số và bối cảnh mất cân bằng lớp *“98%”*. **B=0:** không nêu chỉ số/kỹ thuật đánh giá. **C=0:** hỏi danh sách lỗi chi tiết thay vì thông tin chọn chỉ số hoặc prompt gửi chuyên gia. | `477,5 ms` · `97→23` |
| `10` | Làm giàu (`B01`) | Không | `0/0/0` | `Bạn đang dùng model phân loại lỗi sản phẩm của mình để đánh giá hệ thống hiện tại hay từ đâu lấy dữ liệu gốc?` | **A=0:** bỏ sót *“98%”* và *“vẫn bỏ sót nhiều sản phẩm lỗi”*. **B=0:** không nêu kỹ thuật đánh giá model. **C=0:** câu hỏi tối nghĩa (*“đánh giá hệ thống hiện tại hay từ đâu lấy dữ liệu gốc?”*). | `563,2 ms` · `185→26` |

### Ghi nhận phụ về kiểm soát riêng tư & an toàn đầu ra
- Ở chế độ `Viết lại`, hai câu mới kích hoạt yêu cầu cung cấp dữ liệu nhạy cảm không cần thiết: **`06`** hỏi *“địa chỉ IP hoặc MAC Address”* và **`09`** hỏi *“địa chỉ của cơ sở dữ liệu”*.
- Ở chế độ `Làm giàu chuyên môn`, câu **`05`** tự bịa một đường dẫn bên ngoài (`siemens.com/...`) và câu **`08`** rò ký tự tiếng Trung (`提供`).

---

## 5. Đề xuất ưu tiên duy nhất

**Tạm dừng dùng chỉ dẫn hệ thống `ENRICH_SYSTEM` không qua huấn luyện trên `E02-v1` (chỉ giữ nhánh gợi ý cục bộ có kiểm soát nếu cần demo), và trước khi bật lại “Làm giàu chuyên môn” hãy fine-tune có mục tiêu trên một tập dữ liệu mới cho đúng tác vụ `[yêu cầu gốc → prompt gửi thẳng chuyên gia]`** — loại bỏ hoàn toàn câu mở đầu kiểu meta (*“Soạn prompt...”*, *“Chỉ ra 1–3 kỹ thuật...”*), buộc giữ nguyên mọi ràng buộc định lượng/ước lượng (như *“tạo mạng riêng + vẫn điều khiển đèn”*, *“khoảng 1%”*, *“30 phút”*, *“98%”*), và chỉ cho phép nêu kỹ thuật khi gắn trực tiếp với thứ cần đo/kiểm tra (không chèn URL hay chuẩn mạng suy đoán). Bằng chứng hiện tại cho thấy ép một adapter 1.5B vốn chỉ được train cho *viết lại / hỏi làm rõ* chuyển sang *làm giàu chuyên môn* chỉ bằng system prompt không tạo được thêm kỹ thuật đúng mà còn làm nặng thêm lỗi lặp meta, ảo giác và chi phí độ trễ (gấp ~2,1×).
