# Phase 8 · Demo Streamlit Cục Bộ (`DP-027`, `DP-028`)

> **Phạm vi phê duyệt:** Chủ dự án phê duyệt dựng **demo nội bộ cục bộ** (`127.0.0.1` only) trên máy hiện tại để review luồng tối ưu prompt của `E02-v1`. Mọi phiếu đánh giá trước đó do Codex/Gemini thực hiện vẫn giữ nhãn **đánh giá AI nội bộ**. Không triển khai ra Internet, không tạo PDF, không train thêm, không thay cấu hình mặc định, không `commit`/`push`.

## 1. Truy cập, khởi động và dừng

Bản review tại `http://127.0.0.1:8502` có hai chế độ. **Viết lại** là mặc định. **Làm giàu chuyên môn** dùng cùng adapter E02-v1 với chỉ dẫn riêng. Ba tình huống có gợi ý thuật ngữ soạn sẵn gồm bảo mật mạng gia đình, thu podcast tại nhà và đánh giá dự báo nhu cầu. Các yêu cầu khác dùng chỉ dẫn chung.

Trong lần thử Streamlit trên GPU, Qwen giữ được thuật ngữ gợi ý cho ca mạng tiếng Việt và podcast tiếng Việt. Ca dự báo tiếng Anh hiển thị mẫu dự phòng có ghi nguồn. Kiểm tra thuật ngữ chỉ xác nhận sự hiện diện của từ khóa. Ba ca minh họa chưa đủ để kết luận về độ chính xác chuyên môn trên các miền khác.

- **URL đang chạy (đã kiểm qua trình duyệt):** `http://127.0.0.1:8501`
- **Khởi động lại bằng một lệnh (từ gốc `D:\qwenforprompting`):**
  ```powershell
  .\scripts\demo\start_streamlit.ps1
  ```
  *(Tùy chọn `-Port 8502` để đổi cổng, `-Headless` để không tự mở trình duyệt.)*
- **Cách dừng:** Nhấn `Ctrl+C` trong cửa sổ terminal đang chạy script, hoặc tìm và dừng tiến trình đang giữ cổng `8501`:
  ```powershell
  Get-NetTCPConnection -LocalPort 8501 -State Listen | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
  ```
- **Môi trường & dependency khóa:** `.venv-phase08` (`requirements/phase08.in`, `requirements/phase08-win-py311.lock` — `35` package, gồm `streamlit==1.69.0`, giữ nguyên các pin tương thích chung với `.venv-phase04` như `numpy==2.2.6`, `packaging==26.4`, `pyyaml==6.0.5`). Không sửa `.venv-phase04` hay `requirements/phase04-win-py311.lock`.
- **Tệp chính:** [frontend/app.py](../frontend/app.py) · [demo_service.py](../src/domainprompt/inference/demo_service.py) · [start_streamlit.ps1](../scripts/demo/start_streamlit.ps1) · [test_phase08_demo.py](../tests/unit/test_phase08_demo.py).

## 2. Xác minh model đã chọn và bảo toàn tệp khóa

- **Cấu hình thực tế:** `Qwen2.5-1.5B-Instruct` (`989aa7980e4cf806f80c7fef2b1adb7bc71aa306`) + **`E02-v1`** (`checkpoint-01484`, SHA-256 `359ad51a30a28d7eb6e44f2dec96762bc496ab723ff4ea87f0c693f6efd9713a`), `BF16`, **CUDA Graphs**, `greedy` (`do_sample=False`, `num_beams=1`), `repetition_penalty=1,10`, ngân sách `768 + 256 = 1.024` token, **RAG tắt** (không import `faiss`, chạy được khi thiếu chỉ mục FAISS).
- **Bảo toàn CLI & benchmark cũ:** toàn bộ **`12/12` hash** ghi trong [selected.json](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/selected.json) được xác minh khớp 100% lúc nạp app lẫn trong unit test (`test_selected_json_12_hashes_intact`).
- **Tách riêng thời gian nạp lần đầu (không tính vào E2E):** lần khởi động 1: **`10,28s` nạp + `7,37s` dựng CUDA Graphs**; lần khởi động 2 sau bản vá: **`11,7s` nạp + `6,2s` dựng CUDA Graphs**.
- **An toàn phiên & riêng tư:** dùng `@st.cache_resource` nạp 1 lần/tiến trình, `threading.Lock()` tuần tự hóa khi nhiều tab gửi đồng thời qua KV cache dùng chung, tắt `fileWatcherType` và thống kê sử dụng, lịch sử chỉ lưu trong RAM của từng tab (`st.session_state`), không ghi prompt/đầu ra vào tệp hay log.

## 3. Kết quả kiểm thử thật qua giao diện trình duyệt (`http://127.0.0.1:8501`)

> **Phân biệt rõ:** *Ứng dụng chạy đúng* (luồng giao diện, kiểm lỗi, đối chiếu CLI, cô lập phiên) tách biệt hoàn toàn với *chất lượng đầu ra của Qwen* (giữ nguyên nguyên văn kể cả khi model hỏi sai hoặc lẫn ký tự ngoại ngữ).

### A. Bốn lượt song ngữ (cặp tối giản thiếu/đủ: sơn phòng khách)

| Lượt | Ví dụ | Prompt đã gửi | Đầu ra của Qwen *(nguyên văn)* | E2E (ms) | Token vào → ra | Dừng | Nhận xét chất lượng model *(đánh giá AI)* |
|---|---|---|---|---:|---:|---|---|
| 1 | `VI · Thiếu dữ kiện` | Tính cần mua bao nhiêu lít sơn nước để sơn lại phòng khách nhà tôi. | `Bạn có thể gửi số平方米 của phòng khách và bán kính spray sơn của bạn không?` | `535,4` | `84 → 19` | `EOS` | Nhận ra cần hỏi, nhưng **lẫn chữ Hán (`平方米`)**, sai ý (*"bán kính spray"*), thiếu số lớp & độ phủ. |
| 2 | `VI · Đủ dữ kiện` | Viết lại yêu cầu tính số lít sơn nước cho 64 m² tường phòng khách với 2 lớp sơn (độ phủ 10 m²/L), trình bày 2 dòng, không nêu tên hãng. | `Tính lượng sơn nước cần cho 64 m² tường phòng khách khi mỗi lớp có diện tích 10 m² và 2 lớp sơn. Trình bày 2 dòng, không đưa ra tên hãng.` | `1.096,4` | `112 → 47` | `EOS` | Giữ đủ `64 m²`, `2 lớp`, `2 dòng`, không nêu hãng; diễn đạt nhầm *"độ phủ 10 m²/L"* thành *"diện tích 10 m²"*. |
| 3 | `EN · Missing info` | Calculate how many liters of wall paint I should buy to repaint my living room. | `How big is your living room in square meters so I can calculate the required liters of wall paint?` | `581,7` | `78 → 20` | `EOS` | Hỏi đúng diện tích (m²), còn thiếu số lớp & độ phủ. |
| 4 | `EN · Sufficient info` | Rewrite a request to calculate liters of wall paint for 64 m² of living-room walls with 2 coats (10 m²/L coverage), 2 lines, no brand names. | `Calculate the total liters needed for 64 m² of living-room walls with 2 coats at 10 m² per liter, using 2 lines of paint without mentioning brands.` | `958,6` | `102 → 38` | `EOS` | Giữ đủ số/đơn vị, đổi nhẹ *"2 lines"* → *"2 lines of paint"*. |

*Mục “Chi tiết” ở lượt 4:* `TTFT 208,05 ms · TPOT 19,74 ms · TPS 39,64 token/s · Chờ hàng đợi GPU 0,0 ms`, nạp lần đầu tách riêng (`10,28s` + `7,37s`), hiển thị đúng `12` hash đã xác minh và `RAG=Tắt`.

### B. Đối chiếu trực tiếp với CLI `e02.ps1 -Interactive` (cùng câu `EN · Sufficient info`)
- **CLI:** `Calculate the total liters needed for 64 m² of living-room walls with 2 coats at 10 m² per liter, using 2 lines of paint without mentioning brands.` (`ttft_ms=46,56`, `tpot_ms=18,34`, `tps=51,11`, `e2e_ms=743,47`).
- **UI Streamlit:** `Calculate the total liters needed for 64 m² of living-room walls with 2 coats at 10 m² per liter, using 2 lines of paint without mentioning brands.`
- **Kết luận:** **Khớp nguyên văn 100%** từng ký tự.

### C. Kiểm thử luồng UI, cô lập phiên và lỗi

| Ca kiểm thử | Cách kiểm | Kết quả |
|---|---|---|
| Nút ví dụ chỉ điền ô nhập, không tự chạy | **Thật** (trình duyệt) | **Đạt** — cả 4 nút đều không kích hoạt suy luận |
| Sửa ô nhập sau khi sinh | **Thật** (trình duyệt) | **Đạt** — kết quả cũ vẫn gắn đúng `Prompt đã gửi` trước đó và hiện thông báo đã chỉnh sửa |
| Nút `Xóa` | **Thật** (trình duyệt) | **Đạt** — xóa trống ô nhập và kết quả hiện tại |
| Đầu vào vượt `768` token (`"word " × 850` → `912` token) | **Thật** (trình duyệt) | **Đạt sau sửa** — hiển thị banner tiếng Việt rõ ràng, **không traceback** *(phát hiện và vá lỗi Streamlit nạp lại module bằng `_is_demo_error` + `--server.fileWatcherType none`)* |
| Ký hiệu điều khiển chat (`<\|im_start\|>`) | **Thật** (trình duyệt) | **Đạt** — chặn sạch bằng banner tiếng Việt, không traceback |
| Khôi phục sau lỗi + chuỗi đánh dấu riêng tư `DP028_SENTINEL_9941_NO_LOG` | **Thật** (trình duyệt + quét log) | **Đạt** — chạy lại thành công (`741,4 ms`, `92 → 33` token); **`0` vết** trong `logs/` và log tiến trình nền |
| Hai tab cô lập lịch sử & gửi liên tiếp | **Thật** (2 tab trình duyệt) | **Đạt** — tab 2 mở tức thì (`733 ms`, không nạp lại model), lịch sử trống độc lập; gửi liên tiếp cả 2 tab hoàn tất sạch (`483,9 ms` và `820,5 ms`) |
| GPU bận / hết VRAM OOM (kèm thu hồi cache) | **Mô phỏng fixture** (`test_phase08_demo.py`) | **Đạt** — bắt đúng `DemoGpuBusyError`, `DemoOomError`, gọi cleanup và phục hồi lượt sau |
| Thiếu checkpoint / sai `selected.json` | **Mô phỏng fixture** (`test_phase08_demo.py`) | **Đạt** — báo `DemoCheckpointError` rõ ràng |
| Chạm trần `256` token (`stop=length`) | **Mô phỏng fixture** (`test_phase08_demo.py`) | **Đạt** — bật cờ `truncated_at_limit=True` để hiển thị cảnh báo |
| Thiếu chỉ mục FAISS | **Kiểm cấu trúc** (`demo_service.py`) | **Đạt** — không import `faiss` hay yêu cầu `knowledge_base/vector_store/` |

## 4. Hai prompt Việt–Anh sẵn sàng dùng trình bày ngay

- **Tiếng Việt:** `Viết lại yêu cầu tính số lít sơn nước cho 64 m² tường phòng khách với 2 lớp sơn (độ phủ 10 m²/L), trình bày 2 dòng, không nêu tên hãng.` *(hoặc bấm nút `VI · Đủ dữ kiện`)*
- **Tiếng Anh:** `Calculate how many liters of wall paint I should buy to repaint my living room.` *(hoặc bấm nút `EN · Missing info`)*
