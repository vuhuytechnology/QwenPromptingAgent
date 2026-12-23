"""Build and lock 24 brand-new bilingual evaluation families (WGT001-WGT024, 96 prompts)."""

import json
import re
from datetime import datetime
from pathlib import Path

import yaml
from scripts.evaluation.dp024_gemini_independent import norm_text, raw_lower

from domainprompt.retrieval.e03 import create
from domainprompt.training.inputs import BASE, ROOT, SYSTEM, check, sha, suffix

STUDY = ROOT / "experiments/E02_sft_qlora/implicit_sft_weighting_v1"
DATA_DIR = STUDY / "data"
QA_AUDIT = STUDY / "bilingual_qa_audit.json"
OVERLAP = STUDY / "overlap_audit.json"
EVAL_MANIFEST = STUDY / "eval_manifest.json"
PILOT_ALL = ROOT / "experiments/E02_sft_qlora/implicit_sft_pilot_v1/data/all_120_families.jsonl"

ALL_PRIOR_SOURCES = (
    "data/splits/e02-long-v1/train.jsonl",
    "data/interim/e02-remedial-v2/train.jsonl",
    "experiments/E00_original_model/development.json",
    "experiments/E01_prompt_engineering/pilot_validation.json",
    "experiments/E02_sft_qlora/DP018_pilot_v1/development.json",
    "experiments/E02_sft_qlora/E02_v2_20261222T113845+0700/fresh.json",
    "experiments/E03_rag/validation_faiss_v1/cases.json",
    "experiments/E02_sft_qlora/DP024_bilingual_v1/cases.json",
    "experiments/E02_sft_qlora/DP024_bilingual_v1/clarify_v1/cases.json",
    "experiments/E02_sft_qlora/DP024_gemini_independent_v1/cases.json",
    "experiments/E02_sft_qlora/DP024_gemini_followup_v1/cases.json",
    "experiments/E02_sft_qlora/implicit_sft_pilot_v1/data/all_120_families.jsonl",
)

NUM_RE = re.compile(r"\d+(?:[.,:/×x-]\d+)*")


def norm_num(s: str) -> str:
    return s.replace(",", ".").replace("x", "×")


def extract_prior_texts(path: Path) -> list[str]:
    out: list[str] = []
    if path.suffix == ".jsonl":
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                for k in ("prompt", "input", "instruction", "text"):
                    v = obj.get(k)
                    if isinstance(v, str) and v.strip():
                        out.append(v)
                        break
    else:
        data = json.loads(path.read_text("utf-8"))
        items = data if isinstance(data, list) else data.get("cases", data.get("items", []))
        for item in items:
            if not isinstance(item, dict):
                continue
            for k in ("prompt", "input", "text"):
                v = item.get(k)
                if isinstance(v, str) and v.strip():
                    out.append(v)
                    break
    return out


# Each family dict stores strictly prompt-justified minimal missing info (no over-requirements).
FAMILIES: list[dict] = [
    # --- GENERAL (6) ---
    dict(
        domain="general",
        mold_id="wall_wallpaper",
        given_en="wallpaper roll count for a bedroom",
        given_vi="số cuộn giấy dán tường cho phòng ngủ",
        req_miss_en="wall dimensions (minus doors/windows) and roll coverage/pattern repeat",
        req_miss_vi="kích thước tường cần dán (trừ cửa) và độ phủ/chu kỳ họa tiết mỗi cuộn",
        equiv_en="Asking perimeter + ceiling height + openings, or roll width/length/repeat",
        equiv_vi="Hỏi chu vi + chiều cao trần + diện tích cửa, hoặc rộng/dài/lặp hoa văn cuộn",
        do_not_reask_en="It is for a bedroom",
        do_not_reask_vi="Dán cho phòng ngủ",
        mp_en="Calculate how many rolls of wallpaper I should buy for my bedroom.",
        mt_en="What are the wall dimensions (excluding doors/windows), and what is each roll's size and pattern repeat?",
        mp_vi="Tính cần mua bao nhiêu cuộn giấy dán tường cho phòng ngủ của tôi.",
        mt_vi="Kích thước các bức tường cần dán (trừ cửa) là bao nhiêu và mỗi cuộn rộng dài thế nào, có lặp họa tiết không?",
        sp_en="Rewrite a request to calculate wallpaper rolls for 36 m² net wall area using 5.3 m² rolls with 10% waste, 2 lines, no brand names.",
        st_en="Calculate wallpaper rolls for 36 m² net walls with 5.3 m² rolls and 10% waste in 2 lines. Name no brands.",
        sp_vi="Viết lại yêu cầu tính số cuộn giấy dán tường cho 36 m² tường thực dùng cuộn 5,3 m² kèm hao hụt 10%, 2 dòng, không nêu hãng.",
        st_vi="Tính số cuộn giấy dán tường (36 m² tường, cuộn 5,3 m², hao hụt 10%) trong 2 dòng. Không nêu hãng.",
    ),
    dict(
        domain="general",
        mold_id="freezer_thaw",
        given_en="safe fridge-thaw start time for a frozen turkey",
        given_vi="giờ bắt đầu rã đông gà tây trong ngăn mát",
        req_miss_en="turkey weight and planned cooking time/day",
        req_miss_vi="khối lượng con gà tây và thời điểm dự kiến nấu",
        equiv_en="Asking kg/lb and meal/oven start time",
        equiv_vi="Hỏi số kg/pound và ngày giờ bắt đầu nướng",
        do_not_reask_en="Thawing method is refrigerator (already stated)",
        do_not_reask_vi="Rã đông trong ngăn mát (đã nêu rõ)",
        mp_en="Tell me when to move my frozen turkey into the fridge so it thaws safely in time.",
        mt_en="How heavy is the turkey and when do you plan to start cooking it?",
        mp_vi="Cho biết khi nào cần chuyển con gà tây đông lạnh xuống ngăn mát để kịp rã đông an toàn.",
        mt_vi="Con gà tây nặng bao nhiêu kg và bạn dự kiến bắt đầu nấu vào ngày giờ nào?",
        sp_en="Rewrite a request to schedule fridge thawing for a 6 kg frozen turkey to cook Sunday at 10:00, 2 sentences, no brand names.",
        st_en="Schedule fridge thawing for a 6 kg turkey cooked Sunday at 10:00 in 2 sentences. Name no brands.",
        sp_vi="Viết lại yêu cầu lập lịch rã đông ngăn mát cho gà tây 6 kg để nấu lúc 10:00 Chủ nhật, 2 câu, không nêu hãng.",
        st_vi="Lập lịch rã đông ngăn mát cho gà tây 6 kg nấu lúc 10:00 Chủ nhật trong 2 câu. Không nêu hãng.",
    ),
    dict(
        domain="general",
        mold_id="car_ev_trip",
        given_en="charging stops for an electric car road trip",
        given_vi="số trạm sạc cho chuyến đi xe điện",
        req_miss_en="trip distance, usable vehicle range, start battery %, and min arrival %",
        req_miss_vi="quãng đường, tầm hoạt động xe, pin xuất phát % và mức pin dự phòng tối thiểu %",
        equiv_en="Asking km/miles, car battery range, current SoC, and buffer SoC",
        equiv_vi="Hỏi số km, tầm chạy thực tế mỗi lần sạc, % pin đầu và dự phòng khi đến",
        do_not_reask_en="Vehicle is an electric car (EV)",
        do_not_reask_vi="Phương tiện là xe điện",
        mp_en="Estimate how many fast-charging stops I need for tomorrow's electric car trip.",
        mt_en="How far is the trip, what is your car's real-world range, starting battery %, and minimum reserve %?",
        mp_vi="Ước tính cần dừng sạc nhanh mấy lần cho chuyến đi xe điện ngày mai.",
        mt_vi="Quãng đường bao nhiêu km, tầm chạy thực tế của xe, pin lúc xuất phát và mức pin dự phòng tối thiểu là bao nhiêu %?",
        sp_en="Rewrite a request to plan fast-charging stops for a 520 km EV trip with 340 km range, 90% start charge, and 15% buffer, 3 bullets, no brand names.",
        st_en="Plan fast-charging stops for a 520 km EV trip (340 km range, 90% start, 15% buffer) in 3 bullets. Name no brands.",
        sp_vi="Viết lại yêu cầu lên lịch dừng sạc nhanh cho chuyến xe điện 520 km (tầm 340 km, pin đầu 90%, dự phòng 15%), 3 gạch đầu dòng, không nêu hãng.",
        st_vi="Lên lịch sạc nhanh cho chuyến xe điện 520 km (tầm 340 km, pin 90%, dự phòng 15%) trong 3 gạch đầu dòng. Không nêu hãng.",
    ),
    dict(
        domain="general",
        mold_id="coffee_catering",
        given_en="ground coffee weight and water for a team meeting",
        given_vi="lượng cà phê bột và nước pha cho buổi họp nhóm",
        req_miss_en="guest/cup count and cup serving volume",
        req_miss_vi="số người uống/số tách và dung tích mỗi tách",
        equiv_en="Asking servings/cups and ml/oz per cup (optional brew ratio)",
        equiv_vi="Hỏi số phần/số ly và ml mỗi ly (tỷ lệ pha tùy chọn)",
        do_not_reask_en="Coffee is brewed drip/pour-over with ground coffee",
        do_not_reask_vi="Pha cà phê bột cho buổi họp",
        mp_en="Calculate how many grams of ground coffee and liters of water to brew for our morning meeting.",
        mt_en="How many cups are you serving and roughly how many ml per cup?",
        mp_vi="Tính cần bao nhiêu gam cà phê bột và lít nước để pha cho buổi họp sáng nay.",
        mt_vi="Bạn phục vụ khoảng bao nhiêu tách cà phê và mỗi tách dung tích bao nhiêu ml?",
        sp_en="Rewrite a request to calculate ground coffee and water for 24 cups of 200 ml at a 1:16 brew ratio, 2 lines, no brand names.",
        st_en="Calculate ground coffee and water for 24 cups (200 ml each, 1:16 ratio) in 2 lines. Name no brands.",
        sp_vi="Viết lại yêu cầu tính gam cà phê bột và lít nước cho 24 tách loại 200 ml theo tỷ lệ 1:16, 2 dòng, không nêu hãng.",
        st_vi="Tính cà phê bột và nước cho 24 tách 200 ml (tỷ lệ 1:16) trong 2 dòng. Không nêu hãng.",
    ),
    dict(
        domain="general",
        mold_id="lawn_seed",
        given_en="kg of grass seed to buy for the backyard",
        given_vi="số kg hạt giống cỏ cần mua cho sân sau",
        req_miss_en="lawn area to seed and whether bare-soil new lawn or overseeding",
        req_miss_vi="diện tích sân cần gieo và gieo mới trên đất trống hay gieo dặm cỏ cũ",
        equiv_en="Asking length × width / m² and new vs overseed (or target g/m² rate)",
        equiv_vi="Hỏi dài × rộng / m² và gieo mới hay dặm (hoặc mật độ g/m²)",
        do_not_reask_en="Goal is backyard grass seed quantity",
        do_not_reask_vi="Mục tiêu là lượng hạt giống cỏ sân sau",
        mp_en="Estimate how many kilograms of grass seed I should buy for my backyard.",
        mt_en="How many square meters are you seeding, and is it a brand-new bare lawn or overseeding existing grass?",
        mp_vi="Ước tính cần mua bao nhiêu kg hạt giống cỏ cho khu sân sau nhà tôi.",
        mt_vi="Diện tích cần gieo là bao nhiêu m² và bạn gieo mới hoàn toàn hay gieo dặm lên thảm cỏ cũ?",
        sp_en="Rewrite a request to estimate grass seed for overseeding an 85 m² backyard lawn at 25 g/m², 2 sentences, no brand names.",
        st_en="Estimate grass seed for overseeding 85 m² at 25 g/m² in 2 sentences. Name no brands.",
        sp_vi="Viết lại yêu cầu tính lượng hạt giống cỏ gieo dặm sân 85 m² theo mật độ 25 g/m², 2 câu, không nêu hãng.",
        st_vi="Tính lượng hạt giống cỏ gieo dặm sân 85 m² (25 g/m²) trong 2 câu. Không nêu hãng.",
    ),
    dict(
        domain="general",
        mold_id="battery_powerbank",
        given_en="power bank capacity (Wh) for camping with a laptop",
        given_vi="dung lượng pin dự phòng (Wh) mang đi cắm trại dùng laptop",
        req_miss_en="laptop battery Wh/power draw, daily usage/recharges, and trip days",
        req_miss_vi="dung lượng pin/công suất laptop (Wh/W), số lần sạc mỗi ngày và số ngày đi",
        equiv_en="Asking total Wh needed per day and number of days without outlets",
        equiv_vi="Hỏi mức tiêu thụ Wh/giờ mỗi ngày và tổng số ngày không có điện",
        do_not_reask_en="Device is a laptop on a camping trip",
        do_not_reask_vi="Thiết bị là laptop khi đi cắm trại",
        mp_en="Recommend the minimum power bank capacity in Wh to keep my laptop running while camping.",
        mt_en="What is your laptop's battery capacity (Wh) or draw (W), how many days are you camping, and how many full charges do you need?",
        mp_vi="Gợi ý dung lượng pin dự phòng tối thiểu (Wh) để dùng laptop trong chuyến cắm trại.",
        mt_vi="Pin laptop bao nhiêu Wh (hoặc công suất W), chuyến đi kéo dài mấy ngày và bạn cần sạc đầy bao nhiêu lần?",
        sp_en="Rewrite a request to size a power bank in Wh for a 60 Wh laptop needing 3 full charges at 80% efficiency, 2 lines, no brand names.",
        st_en="Size a power bank (Wh) for a 60 Wh laptop needing 3 charges at 80% efficiency in 2 lines. Name no brands.",
        sp_vi="Viết lại yêu cầu chọn pin dự phòng (Wh) cho laptop pin 60 Wh cần sạc đầy 3 lần với hiệu suất 80%, 2 dòng, không nêu hãng.",
        st_vi="Chọn pin dự phòng (Wh) cho laptop 60 Wh cần 3 lần sạc (hiệu suất 80%) trong 2 dòng. Không nêu hãng.",
    ),
    # --- SOFTWARE ENGINEERING (6) ---
    dict(
        domain="software_engineering",
        mold_id="db_conn_pool",
        given_en="database connection pool size per API instance",
        given_vi="cỡ connection pool CSDL cho mỗi instance API",
        req_miss_en="API instance count, DB max_connections (with admin reserve), and CPU/concurrency profile",
        req_miss_vi="số instance API, max_connections của DB (phần dự phòng) và đặc tính tải/CPU",
        equiv_en="Asking DB connection limit, number of app replicas, and peak concurrent DB queries",
        equiv_vi="Hỏi giới hạn kết nối DB, số replica ứng dụng và số truy vấn đồng thời",
        do_not_reask_en="It is a per-instance connection pool for an API",
        do_not_reask_vi="Cấu hình connection pool cho mỗi instance API",
        mp_en="Choose the maximum database connection pool size for each API service instance.",
        mt_en="How many API instances run at peak, what is the database max_connections cap (minus admin slots), and how heavy is query concurrency?",
        mp_vi="Chọn kích thước connection pool CSDL tối đa cho mỗi instance dịch vụ API.",
        mt_vi="Lúc cao điểm có bao nhiêu instance API, DB giới hạn max_connections bao nhiêu (trừ kết nối quản trị) và tải đồng thời ra sao?",
        sp_en="Rewrite a request to size per-instance DB pools for 12 API replicas sharing 200 max connections (20 reserved), 3 bullets, no code.",
        st_en="Size per-instance DB pools for 12 API replicas sharing 200 max connections (20 reserved) in 3 bullets. Include no code.",
        sp_vi="Viết lại yêu cầu chọn pool DB cho 12 replica API chia sẻ 200 kết nối tối đa (chừa 20 quản trị), 3 gạch đầu dòng, không mã.",
        st_vi="Chọn pool DB mỗi replica (12 API, 200 kết nối tối đa, chừa 20) trong 3 gạch đầu dòng. Không mã.",
    ),
    dict(
        domain="software_engineering",
        mold_id="retry_backoff",
        given_en="HTTP retry count and exponential backoff cap",
        given_vi="số lần thử lại HTTP và trần exponential backoff",
        req_miss_en="caller timeout/latency SLA and whether the endpoint is idempotent",
        req_miss_vi="timeout/SLA độ trễ của phía gọi và endpoint có idempotent hay không",
        equiv_en="Asking max end-to-end wait budget and side-effect/idempotency safety",
        equiv_vi="Hỏi ngân sách thời gian chờ tối đa và tính an toàn khi gửi lại yêu cầu",
        do_not_reask_en="Policy uses exponential backoff for HTTP calls",
        do_not_reask_vi="Cơ chế thử lại HTTP theo exponential backoff",
        mp_en="Set the retry count and exponential backoff cap for our outbound payment-webhook HTTP client.",
        mt_en="What is your caller timeout budget/SLA, and are the outbound calls safely idempotent on retries?",
        mp_vi="Đặt số lần retry và trần exponential backoff cho HTTP client gọi webhook thanh toán.",
        mt_vi="Timeout/SLA phía gọi tối đa bao lâu và các lệnh gọi webhook có đảm bảo idempotent khi retry không?",
        sp_en="Rewrite a request to set HTTP retries and backoff cap for an idempotent webhook with a 15 s caller timeout, 2 sentences, no code.",
        st_en="Set HTTP retries and backoff cap for an idempotent webhook with a 15 s timeout in 2 sentences. Include no code.",
        sp_vi="Viết lại yêu cầu chọn retry và trần backoff cho webhook idempotent có timeout phía gọi 15 s, 2 câu, không mã.",
        st_vi="Chọn retry và trần backoff cho webhook idempotent (timeout 15 s) trong 2 câu. Không mã.",
    ),
    dict(
        domain="software_engineering",
        mold_id="bloom_filter",
        given_en="Bloom filter bit array size and hash count",
        given_vi="kích thước mảng bit và số hàm băm cho Bloom filter",
        req_miss_en="expected inserted element count and target false-positive rate",
        req_miss_vi="số phần tử dự kiến chèn và tỷ lệ dương tính giả (false positive) chấp nhận",
        equiv_en="Asking n items and p FP probability (or RAM cap)",
        equiv_vi="Hỏi số lượng mục n và xác suất báo nhầm p (hoặc giới hạn RAM)",
        do_not_reask_en="Data structure is a Bloom filter",
        do_not_reask_vi="Cấu trúc dữ liệu là Bloom filter",
        mp_en="Size the bit array and hash-function count for a Bloom filter checking blocked URLs.",
        mt_en="How many URLs do you expect to insert, and what false-positive rate can you tolerate?",
        mp_vi="Tính kích thước mảng bit và số hàm băm cho Bloom filter kiểm tra URL bị chặn.",
        mt_vi="Bạn dự kiến chèn bao nhiêu URL và chấp nhận tỷ lệ báo nhầm (false positive) tối đa bao nhiêu?",
        sp_en="Rewrite a request to size a Bloom filter for 2000000 URLs with a 1% false-positive rate, 2 lines, no code.",
        st_en="Size a Bloom filter for 2000000 URLs at 1% false-positive rate in 2 lines. Include no code.",
        sp_vi="Viết lại yêu cầu tính Bloom filter cho 2000000 URL với tỷ lệ báo nhầm 1%, 2 dòng, không mã.",
        st_vi="Tính Bloom filter (2000000 URL, báo nhầm 1%) trong 2 dòng. Không mã.",
    ),
    dict(
        domain="software_engineering",
        mold_id="circuit_breaker",
        given_en="circuit breaker failure threshold and open duration",
        given_vi="ngưỡng lỗi và thời gian mở cho circuit breaker",
        req_miss_en="baseline error rate, typical downstream recovery time, and request volume",
        req_miss_vi="tỷ lệ lỗi nền bình thường, thời gian phục hồi của dịch vụ đích và lưu lượng gọi",
        equiv_en="Asking normal failure %, outage duration, and req/s to size sampling window",
        equiv_vi="Hỏi % lỗi nền, thời gian sập thường gặp và số req/s để chọn cửa sổ đánh giá",
        do_not_reask_en="Pattern is a circuit breaker",
        do_not_reask_vi="Mẫu thiết kế là circuit breaker",
        mp_en="Configure the failure threshold and open-state cooldown for our recommendation circuit breaker.",
        mt_en="What is the normal baseline error rate, typical request rate, and how long does the downstream service take to recover?",
        mp_vi="Cấu hình ngưỡng lỗi và thời gian chờ trạng thái mở cho circuit breaker của dịch vụ gợi ý.",
        mt_vi="Tỷ lệ lỗi nền bình thường bao nhiêu, lưu lượng gọi cỡ nào và dịch vụ đích thường mất bao lâu để phục hồi?",
        sp_en="Rewrite a request to tune a circuit breaker for 1% baseline error, 400 req/s, and 20 s recovery time, 3 bullets, no library names.",
        st_en="Tune a circuit breaker (1% baseline error, 400 req/s, 20 s recovery) in 3 bullets. Name no libraries.",
        sp_vi="Viết lại yêu cầu chỉnh circuit breaker (lỗi nền 1%, 400 req/s, phục hồi 20 s), 3 gạch đầu dòng, không nêu thư viện.",
        st_vi="Chỉnh circuit breaker (lỗi nền 1%, 400 req/s, phục hồi 20 s) trong 3 gạch đầu dòng. Không nêu thư viện.",
    ),
    dict(
        domain="software_engineering",
        mold_id="graphql_batch_ttl",
        given_en="TTL for cached GraphQL persisted queries",
        given_vi="thời hạn TTL cho cache truy vấn GraphQL cố định",
        req_miss_en="acceptable data staleness and whether event-driven invalidation exists",
        req_miss_vi="mức chấp nhận dữ liệu cũ (staleness) và có cơ chế xóa cache theo sự kiện không",
        equiv_en="Asking how fresh responses must be and if writes purge cache keys",
        equiv_vi="Hỏi dữ liệu được phép trễ tối đa bao lâu và khi cập nhật có chủ động purge cache không",
        do_not_reask_en="Caching applies to GraphQL persisted queries",
        do_not_reask_vi="Cache áp dụng cho truy vấn GraphQL cố định",
        mp_en="Choose a cache TTL for our public GraphQL product-catalog persisted queries.",
        mt_en="How stale can catalog data be to shoppers, and do updates trigger active cache invalidation?",
        mp_vi="Chọn thời hạn TTL cache cho các truy vấn GraphQL cố định của danh mục sản phẩm công khai.",
        mt_vi="Dữ liệu danh mục được phép trễ tối đa bao lâu và khi đổi giá/tồn kho có chủ động xóa cache không?",
        sp_en="Rewrite a request to pick cache TTL for public GraphQL queries allowing 60 s staleness with no active purge, 2 sentences, no vendor names.",
        st_en="Pick cache TTL for GraphQL queries (60 s max staleness, no active purge) in 2 sentences. Name no vendors.",
        sp_vi="Viết lại yêu cầu chọn TTL cache cho GraphQL công khai chấp nhận trễ 60 s và không purge chủ động, 2 câu, không nêu hãng.",
        st_vi="Chọn TTL cache GraphQL (trễ tối đa 60 s, không purge chủ động) trong 2 câu. Không nêu hãng.",
    ),
    dict(
        domain="software_engineering",
        mold_id="cdc_lag_alert",
        given_en="CDC replication lag alert threshold",
        given_vi="ngưỡng cảnh báo độ trễ sao chép CDC",
        req_miss_en="downstream freshness SLA and normal peak lag baseline",
        req_miss_vi="SLA độ tươi dữ liệu phía tiêu thụ và độ trễ đỉnh bình thường",
        equiv_en="Asking max acceptable delay before business impact and usual p95/peak lag",
        equiv_vi="Hỏi độ trễ tối đa ảnh hưởng nghiệp vụ và mức lag p95/đỉnh ngày thường",
        do_not_reask_en="Pipeline uses CDC replication",
        do_not_reask_vi="Luồng dữ liệu dùng sao chép CDC",
        mp_en="Set the alert threshold for replication lag on our analytics CDC pipeline.",
        mt_en="What is your normal peak replication lag and the maximum delay allowed by your analytics freshness SLA?",
        mp_vi="Đặt ngưỡng cảnh báo độ trễ sao chép cho pipeline CDC phân tích.",
        mt_vi="Độ trễ đỉnh bình thường là bao nhiêu và SLA độ tươi của báo cáo phân tích cho phép trễ tối đa bao lâu?",
        sp_en="Rewrite a request to set CDC lag alerts for 10 s normal peak lag and a 120 s analytics SLA, 2 lines, no tool names.",
        st_en="Set CDC lag alerts (10 s normal peak, 120 s SLA) in 2 lines. Name no tools.",
        sp_vi="Viết lại yêu cầu đặt cảnh báo lag CDC (đỉnh thường 10 s, SLA 120 s), 2 dòng, không nêu công cụ.",
        st_vi="Đặt cảnh báo lag CDC (đỉnh thường 10 s, SLA 120 s) trong 2 dòng. Không nêu công cụ.",
    ),
    # --- CYBERSECURITY (6) ---
    dict(
        domain="cybersecurity",
        mold_id="mfa_lockout",
        given_en="MFA failed-attempt lockout threshold and duration",
        given_vi="ngưỡng khóa tạm thời khi nhập sai MFA",
        req_miss_en="account risk tier (admin vs consumer), support unlock capacity, and step-up controls",
        req_miss_vi="mức rủi ro tài khoản (quản trị hay khách hàng), năng lực mở khóa và biện pháp phụ (CAPTCHA/backoff)",
        equiv_en="Asking user type/sensitivity, helpdesk capacity, and whether soft throttling exists",
        equiv_vi="Hỏi loại tài khoản, tải đội hỗ trợ mở khóa và có chặn nhịp/CAPTCHA trước không",
        do_not_reask_en="Lockout is specifically for failed MFA attempts",
        do_not_reask_vi="Áp dụng cho trường hợp nhập sai mã MFA",
        mp_en="Define the failed-MFA lockout threshold and cooldown duration for our web app.",
        mt_en="Is this for privileged admins or general customers, what is your helpdesk unlock capacity, and do you use progressive backoff or CAPTCHA?",
        mp_vi="Quy định số lần nhập sai MFA tối đa và thời gian khóa tạm thời cho ứng dụng web.",
        mt_vi="Áp dụng cho tài khoản quản trị hay khách hàng phổ thông, đội hỗ trợ chịu nổi bao nhiêu ca mở khóa và có backoff/CAPTCHA không?",
        sp_en="Rewrite a request to set MFA lockout for customer accounts with 24/7 self-service reset and no hard lockout, 3 bullets, no vendor names.",
        st_en="Set customer MFA lockout policy (24/7 self-service reset, no hard lockout) in 3 bullets. Name no vendors.",
        sp_vi="Viết lại yêu cầu đặt ngưỡng khóa MFA cho khách hàng có tự khôi phục 24/7 và không khóa cứng, 3 gạch đầu dòng, không nêu hãng.",
        st_vi="Đặt ngưỡng khóa MFA khách hàng (tự khôi phục 24/7, không khóa cứng) trong 3 gạch đầu dòng. Không nêu hãng.",
    ),
    dict(
        domain="cybersecurity",
        mold_id="audit_log_ret",
        given_en="immutable audit log retention period",
        given_vi="thời hạn lưu trữ nhật ký kiểm toán bất biến",
        req_miss_en="regulatory/legal compliance requirements and hot-vs-cold storage cost budget",
        req_miss_vi="yêu cầu pháp lý/tuân thủ ngành và ngân sách lưu trữ nóng/lạnh",
        equiv_en="Asking compliance framework (SOC2/PCI/etc.), dispute window, and storage tier cap",
        equiv_vi="Hỏi tiêu chuẩn tuân thủ, thời gian điều tra tranh chấp và ngân sách lưu nóng/lạnh",
        do_not_reask_en="Logs are immutable security audit logs",
        do_not_reask_vi="Là nhật ký kiểm toán bảo mật bất biến",
        mp_en="Decide how long we must keep immutable security audit logs in our archive.",
        mt_en="Which compliance or legal rules set your minimum retention, and how much hot vs cold storage budget do you have?",
        mp_vi="Quyết định thời hạn cần lưu trữ nhật ký kiểm toán bảo mật bất biến trong kho lưu trữ.",
        mt_vi="Quy định pháp lý/tuân thủ nào ấn định thời hạn tối thiểu và ngân sách lưu nóng/lạnh của bạn ra sao?",
        sp_en="Rewrite a request to plan immutable audit log retention for 365 days hot and 7 years cold archive, 2 sentences, no vendor names.",
        st_en="Plan immutable audit log retention (365 days hot, 7 years cold) in 2 sentences. Name no vendors.",
        sp_vi="Viết lại yêu cầu lập chính sách lưu audit log bất biến 365 ngày nóng và 7 năm lạnh, 2 câu, không nêu hãng.",
        st_vi="Lập chính sách lưu audit log bất biến (365 ngày nóng, 7 năm lạnh) trong 2 câu. Không nêu hãng.",
    ),
    dict(
        domain="cybersecurity",
        mold_id="bug_bounty_sev",
        given_en="severity rating for a vulnerability report",
        given_vi="xếp hạng mức độ nghiêm trọng cho báo cáo lỗ hổng",
        req_miss_en="authentication/interaction prerequisites, data/system impact, and exploitability",
        req_miss_vi="điều kiện tiên quyết (cần đăng nhập/tương tác không), phạm vi dữ liệu bị ảnh hưởng và độ dễ khai thác",
        equiv_en="Asking privileges needed, confidentiality/integrity blast radius, and reproducibility",
        equiv_vi="Hỏi quyền cần có, tài sản/dữ liệu bị tác động và khả năng tái lập khai thác",
        do_not_reask_en="Task is assigning a severity tier",
        do_not_reask_vi="Mục tiêu là phân loại mức nghiêm trọng",
        mp_en="Assign a severity tier to the newly submitted bug-bounty vulnerability report.",
        mt_en="What privileges or user interaction are required, what data or actions are exposed, and is it reliably exploitable?",
        mp_vi="Xếp mức độ nghiêm trọng cho báo cáo lỗ hổng bug-bounty vừa gửi về.",
        mt_vi="Cần quyền hay tương tác người dùng nào để khai thác, dữ liệu/chức năng nào bị lộ và có dễ tái lập không?",
        sp_en="Rewrite a request to rate an unauthenticated read-only leak affecting 500 internal logs with no PII, 2 lines, no program names.",
        st_en="Rate an unauthenticated read-only leak of 500 non-PII internal logs in 2 lines. Name no programs.",
        sp_vi="Viết lại yêu cầu xếp mức cho lỗi đọc không cần đăng nhập làm lộ 500 log nội bộ không chứa PII, 2 dòng, không nêu tên chương trình.",
        st_vi="Xếp mức lỗi lộ đọc không đăng nhập (500 log nội bộ, không PII) trong 2 dòng. Không nêu chương trình.",
    ),
    dict(
        domain="cybersecurity",
        mold_id="tls_cipher_min",
        given_en="minimum TLS version and cipher policy",
        given_vi="phiên bản TLS tối thiểu và chính sách bộ mã hóa",
        req_miss_en="oldest client/device compatibility need and any regulatory standard",
        req_miss_vi="thiết bị/trình duyệt cũ nhất còn phải hỗ trợ và chuẩn tuân thủ áp dụng",
        equiv_en="Asking legacy client traffic share and compliance mandate (e.g., TLS 1.2 vs 1.3)",
        equiv_vi="Hỏi tỷ lệ client cũ không hỗ trợ TLS 1.3 và quy định ngành bắt buộc",
        do_not_reask_en="Scope is TLS version/cipher configuration",
        do_not_reask_vi="Phạm vi là cấu hình TLS và bộ mã hóa",
        mp_en="Define the minimum TLS version and cipher-suite baseline for our public HTTPS gateway.",
        mt_en="What are the oldest client browsers or devices you must still support, and do any compliance rules mandate a baseline?",
        mp_vi="Quy định phiên bản TLS tối thiểu và bộ mã hóa cơ bản cho cổng HTTPS công khai.",
        mt_vi="Các trình duyệt hoặc thiết bị cũ nhất còn bắt buộc hỗ trợ là gì và có chuẩn tuân thủ nào quy định không?",
        sp_en="Rewrite a request to set a TLS 1.3 baseline supporting 0% legacy clients under a strict internal mandate, 2 sentences, no vendor names.",
        st_en="Set a TLS 1.3 baseline with 0% legacy clients under strict internal mandate in 2 sentences. Name no vendors.",
        sp_vi="Viết lại yêu cầu đặt chuẩn TLS 1.3 cho cổng HTTPS (0% client cũ, chính sách nội bộ nghiêm ngặt), 2 câu, không nêu hãng.",
        st_vi="Đặt chuẩn TLS 1.3 (0% client cũ, nội bộ nghiêm ngặt) trong 2 câu. Không nêu hãng.",
    ),
    dict(
        domain="cybersecurity",
        mold_id="pam_session_ttl",
        given_en="max privileged PAM/SSH session duration",
        given_vi="thời lượng tối đa phiên quản trị PAM/SSH",
        req_miss_en="typical maintenance task length and whether re-auth interrupts running jobs",
        req_miss_vi="độ dài tác vụ bảo trì thông thường và việc xác thực lại có làm gián đoạn tác vụ không",
        equiv_en="Asking session duration needed and idle vs hard cap tolerance",
        equiv_vi="Hỏi thời gian thao tác thực tế và phân biệt ngắt nhàn rỗi hay ngắt cứng",
        do_not_reask_en="Sessions are privileged admin PAM/SSH sessions",
        do_not_reask_vi="Là phiên quản trị đặc quyền PAM/SSH",
        mp_en="Pick a maximum session timeout for privileged production SSH access through PAM.",
        mt_en="How long do typical maintenance tasks take, and does forced re-authentication safely resume or kill active jobs?",
        mp_vi="Chọn thời lượng tối đa cho phiên truy cập SSH sản xuất đặc quyền qua PAM.",
        mt_vi="Tác vụ bảo trì thường kéo dài bao lâu và việc buộc xác thực lại có làm đứt phiên công việc đang chạy không?",
        sp_en="Rewrite a request to set PAM SSH max duration for 30 min maintenance tasks where re-auth does not kill background jobs, 2 lines, no vendor names.",
        st_en="Set PAM SSH max duration for 30 min tasks (re-auth preserves background jobs) in 2 lines. Name no vendors.",
        sp_vi="Viết lại yêu cầu đặt thời lượng phiên PAM SSH cho tác vụ 30 phút (xác thực lại không tắt job nền), 2 dòng, không nêu hãng.",
        st_vi="Đặt thời lượng PAM SSH (tác vụ 30 phút, không tắt job nền) trong 2 dòng. Không nêu hãng.",
    ),
    dict(
        domain="cybersecurity",
        mold_id="canary_rule_test",
        given_en="detection rule deployment mode (alert-only vs block)",
        given_vi="chế độ triển khai luật phát hiện (chỉ cảnh báo hay chặn)",
        req_miss_en="observed false-positive rate and business blast radius of a false block",
        req_miss_vi="tỷ lệ báo nhầm thực đo và mức ảnh hưởng nếu chặn nhầm lưu lượng hợp lệ",
        equiv_en="Asking shadow-mode FP metrics and outage cost of blocking good traffic",
        equiv_vi="Hỏi số liệu chạy thử báo nhầm và chi phí gián đoạn khi chặn nhầm",
        do_not_reask_en="Choice is between alert-only and active blocking",
        do_not_reask_vi="Đang chọn giữa chỉ cảnh báo hay chặn chủ động",
        mp_en="Decide whether our new WAF detection rule should launch in alert-only or blocking mode.",
        mt_en="What false-positive rate did shadow testing show, and how severe is the impact of blocking a legitimate request?",
        mp_vi="Quyết định luật phát hiện WAF mới nên bật ở chế độ chỉ cảnh báo hay chặn ngay.",
        mt_vi="Kết quả chạy thử ghi nhận tỷ lệ báo nhầm bao nhiêu và nếu chặn nhầm thì thiệt hại nghiệp vụ lớn cỡ nào?",
        sp_en="Rewrite a request to pick WAF rule mode given 0.2% false positives and high checkout-outage risk, 2 sentences, no vendor names.",
        st_en="Pick WAF rule mode (0.2% false positives, high checkout-outage risk) in 2 sentences. Name no vendors.",
        sp_vi="Viết lại yêu cầu chọn chế độ luật WAF (báo nhầm 0,2%, rủi ro gián đoạn thanh toán cao), 2 câu, không nêu hãng.",
        st_vi="Chọn chế độ luật WAF (0,2% báo nhầm, rủi ro thanh toán cao) trong 2 câu. Không nêu hãng.",
    ),
    # --- MACHINE LEARNING (6) ---
    dict(
        domain="machine_learning",
        mold_id="rag_chunk_ovl",
        given_en="RAG document chunk size and overlap",
        given_vi="kích thước đoạn (chunk) và phần chồng lấn cho RAG",
        req_miss_en="document structure/length, query type (factoid vs synthesis), and context token budget",
        req_miss_vi="cấu trúc/độ dài tài liệu, dạng câu hỏi (tra sự kiện hay tổng hợp) và giới hạn token ngữ cảnh",
        equiv_en="Asking average section length, retrieval k / context window, and question style",
        equiv_vi="Hỏi độ dài mục tài liệu, số đoạn truy xuất / cửa sổ ngữ cảnh và kiểu truy vấn",
        do_not_reask_en="Pipeline is RAG chunking",
        do_not_reask_vi="Bước đang cấu hình là cắt chunk cho RAG",
        mp_en="Choose a chunk size and overlap for indexing our internal docs in a RAG pipeline.",
        mt_en="How long are typical document sections, are queries short factoids or multi-paragraph, and what is your context token budget?",
        mp_vi="Chọn kích thước chunk và độ chồng lấn khi lập chỉ mục tài liệu nội bộ cho RAG.",
        mt_vi="Mỗi mục tài liệu dài khoảng bao nhiêu, câu hỏi thiên về tra cứu ngắn hay tổng hợp dài và giới hạn token ngữ cảnh là bao nhiêu?",
        sp_en="Rewrite a request to pick RAG chunk size and overlap for 400-token FAQ sections, factoid queries, and a 2048-token budget, 3 bullets, no framework names.",
        st_en="Pick RAG chunk size/overlap (400-token sections, factoid queries, 2048-token budget) in 3 bullets. Name no frameworks.",
        sp_vi="Viết lại yêu cầu chọn chunk và overlap cho RAG (mục FAQ 400 token, hỏi ngắn, trần 2048 token), 3 gạch đầu dòng, không nêu framework.",
        st_vi="Chọn chunk/overlap RAG (mục 400 token, hỏi ngắn, trần 2048 token) trong 3 gạch đầu dòng. Không nêu framework.",
    ),
    dict(
        domain="machine_learning",
        mold_id="drift_retrain",
        given_en="automatic model retraining trigger threshold",
        given_vi="ngưỡng kích hoạt huấn luyện lại mô hình tự động",
        req_miss_en="ground-truth label delay, retrain compute cost, and acceptable accuracy drop",
        req_miss_vi="độ trễ có nhãn thật, chi phí GPU mỗi lần train lại và mức tụt độ chính xác chấp nhận được",
        equiv_en="Asking labeling lag, budget per retrain, and metric degradation SLA",
        equiv_vi="Hỏi thời gian chờ nhãn, chi phí train lại và biên độ giảm hiệu năng cho phép",
        do_not_reask_en="Trigger is for automatic retraining",
        do_not_reask_vi="Mục tiêu là ngưỡng tự động train lại",
        mp_en="Set the performance-drop threshold that automatically triggers retraining of our fraud classifier.",
        mt_en="How long do ground-truth labels take to arrive, how costly is each retrain run, and what accuracy drop hurts the business?",
        mp_vi="Đặt ngưỡng tụt hiệu năng để tự động huấn luyện lại mô hình phát hiện gian lận.",
        mt_vi="Mất bao lâu mới có nhãn thật, mỗi lần train lại tốn bao nhiêu chi phí và mức tụt độ chính xác tối đa chấp nhận được là gì?",
        sp_en="Rewrite a request to set auto-retrain triggers for 7-day label lag, low GPU cost, and a 2% F1 drop tolerance, 2 sentences, no tool names.",
        st_en="Set auto-retrain triggers (7-day label lag, low GPU cost, 2% F1 drop) in 2 sentences. Name no tools.",
        sp_vi="Viết lại yêu cầu đặt ngưỡng tự train lại (trễ nhãn 7 ngày, chi phí thấp, chịu tụt 2% F1), 2 câu, không nêu công cụ.",
        st_vi="Đặt ngưỡng tự train lại (trễ nhãn 7 ngày, chi phí thấp, tụt 2% F1) trong 2 câu. Không nêu công cụ.",
    ),
    dict(
        domain="machine_learning",
        mold_id="batch_infer_pad",
        given_en="GPU batch size for offline LLM inference",
        given_vi="kích thước batch GPU cho suy luận LLM ngoại tuyến",
        req_miss_en="free GPU VRAM, typical/max sequence length, and throughput vs latency priority",
        req_miss_vi="VRAM GPU khả dụng, độ dài chuỗi TB/tối đa và ưu tiên thông lượng hay độ trễ",
        equiv_en="Asking model memory footprint/GPU size and prompt+output token lengths",
        equiv_vi="Hỏi bộ nhớ GPU trống và độ dài token đầu vào + đầu ra",
        do_not_reask_en="Workload is offline LLM batch inference on GPU",
        do_not_reask_vi="Tác vụ là suy luận lô LLM ngoại tuyến trên GPU",
        mp_en="Choose the GPU batch size for running our offline LLM summarization job.",
        mt_en="How much free GPU VRAM remains after loading the model, and what are the typical and maximum input+output token lengths?",
        mp_vi="Chọn kích thước batch GPU khi chạy tác vụ tóm tắt LLM ngoại tuyến.",
        mt_vi="Sau khi nạp model còn trống bao nhiêu VRAM và độ dài token vào+ra trung bình/tối đa là bao nhiêu?",
        sp_en="Rewrite a request to pick offline LLM batch size for 12 GB free VRAM and 512-token max sequences, 2 lines, no engine names.",
        st_en="Pick offline LLM batch size (12 GB free VRAM, 512-token max) in 2 lines. Name no engines.",
        sp_vi="Viết lại yêu cầu chọn batch LLM ngoại tuyến (12 GB VRAM trống, chuỗi tối đa 512 token), 2 dòng, không nêu engine.",
        st_vi="Chọn batch LLM ngoại tuyến (12 GB VRAM trống, tối đa 512 token) trong 2 dòng. Không nêu engine.",
    ),
    dict(
        domain="machine_learning",
        mold_id="ab_eval_sample",
        given_en="sample size per variant for a model A/B test",
        given_vi="cỡ mẫu mỗi nhánh cho kiểm thử A/B mô hình",
        req_miss_en="baseline rate, minimum detectable effect (MDE), and power/significance target",
        req_miss_vi="tỷ lệ nền hiện tại, mức chênh lệch tối thiểu cần phát hiện (MDE) và power/mức ý nghĩa",
        equiv_en="Asking current metric baseline, smallest lift worth detecting, and alpha/power",
        equiv_vi="Hỏi chỉ số nền, mức tăng tối thiểu muốn bắt được và ngưỡng tin cậy/power",
        do_not_reask_en="Experiment is a two-variant A/B test",
        do_not_reask_vi="Thí nghiệm là kiểm thử A/B hai nhánh",
        mp_en="Calculate how many users per variant we need for our ranking-model A/B test.",
        mt_en="What is the baseline metric rate, minimum detectable effect (MDE), and desired alpha/power levels?",
        mp_vi="Tính cần bao nhiêu người dùng mỗi nhánh cho thử nghiệm A/B mô hình xếp hạng.",
        mt_vi="Tỷ lệ nền hiện tại là bao nhiêu, chênh lệch tối thiểu cần phát hiện (MDE) và mức alpha/power mong muốn là gì?",
        sp_en="Rewrite a request to size an A/B test for a 4% baseline CTR, 0.5% MDE, 5% alpha, and 80% power, 2 lines, no package names.",
        st_en="Size an A/B test (4% baseline CTR, 0.5% MDE, 5% alpha, 80% power) in 2 lines. Name no packages.",
        sp_vi="Viết lại yêu cầu tính cỡ mẫu A/B test (CTR nền 4%, MDE 0,5%, alpha 5%, power 80%), 2 dòng, không nêu thư viện.",
        st_vi="Tính cỡ mẫu A/B (CTR 4%, MDE 0,5%, alpha 5%, power 80%) trong 2 dòng. Không nêu thư viện.",
    ),
    dict(
        domain="machine_learning",
        mold_id="distill_ratio",
        given_en="loss mix ratio between teacher soft labels and gold labels",
        given_vi="tỷ lệ trộn loss giữa nhãn mềm teacher và nhãn thật",
        req_miss_en="teacher vs gold accuracy gap, label noise level, and student capacity",
        req_miss_vi="độ chính xác teacher so với nhãn thật, mức nhiễu nhãn và quy mô student",
        equiv_en="Asking how trustworthy gold labels are vs teacher quality and student size",
        equiv_vi="Hỏi mức độ sạch của nhãn gốc, chất lượng teacher và dung lượng student",
        do_not_reask_en="Training uses knowledge distillation with both teacher and gold labels",
        do_not_reask_vi="Huấn luyện chưng cất kết hợp nhãn teacher và nhãn thật",
        mp_en="Pick the weighting ratio between teacher soft-label loss and gold-label loss during distillation.",
        mt_en="How accurate is the teacher versus the gold labels, how noisy are the gold labels, and how much smaller is the student?",
        mp_vi="Chọn tỷ lệ trộn giữa loss nhãn mềm teacher và loss nhãn thật khi chưng cất mô hình.",
        mt_vi="Teacher chính xác hơn hay kém nhãn thật, nhãn thật có nhiễu nhiều không và student nhỏ hơn teacher bao nhiêu?",
        sp_en="Rewrite a request to pick distillation mix ratio for a 94% teacher, clean gold labels, and a 3× smaller student, 2 sentences, no library names.",
        st_en="Pick distillation mix ratio (94% teacher, clean gold labels, 3× smaller student) in 2 sentences. Name no libraries.",
        sp_vi="Viết lại yêu cầu chọn tỷ lệ chưng cất (teacher 94%, nhãn gốc sạch, student nhỏ hơn 3×), 2 câu, không nêu thư viện.",
        st_vi="Chọn tỷ lệ chưng cất (teacher 94%, nhãn sạch, student nhỏ 3×) trong 2 câu. Không nêu thư viện.",
    ),
    dict(
        domain="machine_learning",
        mold_id="embed_dim_trunc",
        given_en="truncated Matryoshka embedding dimension",
        given_vi="số chiều rút gọn cho vector Matryoshka embedding",
        req_miss_en="corpus vector count / RAM budget and acceptable recall drop vs full dimension",
        req_miss_vi="số vector/ngân sách RAM và mức tụt recall chấp nhận so với chiều đầy đủ",
        equiv_en="Asking index scale, memory limit, and minimum retrieval recall target",
        equiv_vi="Hỏi quy mô kho vector, giới hạn bộ nhớ và mục tiêu recall tối thiểu",
        do_not_reask_en="Embeddings support Matryoshka truncation",
        do_not_reask_vi="Embedding đã hỗ trợ cắt chiều Matryoshka",
        mp_en="Choose which truncated dimension to keep for our Matryoshka search embeddings.",
        mt_en="How many vectors are indexed (or what is your RAM cap), and how much recall drop vs full dimension can you accept?",
        mp_vi="Chọn số chiều rút gọn cần giữ cho các vector tìm kiếm Matryoshka embedding.",
        mt_vi="Kho có bao nhiêu vector (hoặc giới hạn RAM) và bạn chấp nhận tụt recall bao nhiêu so với đủ chiều?",
        sp_en="Rewrite a request to pick Matryoshka dimension for 5000000 vectors in 8 GB RAM with at most 2% recall drop, 2 lines, no vector-DB names.",
        st_en="Pick Matryoshka dimension (5000000 vectors, 8 GB RAM, ≤2% recall drop) in 2 lines. Name no vector DBs.",
        sp_vi="Viết lại yêu cầu chọn chiều Matryoshka (5000000 vector, RAM 8 GB, tụt tối đa 2% recall), 2 dòng, không nêu DB.",
        st_vi="Chọn chiều Matryoshka (5000000 vector, 8 GB RAM, tụt ≤2% recall) trong 2 dòng. Không nêu DB.",
    ),
]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", "utf-8")


def main() -> None:
    from transformers import AutoTokenizer

    check(len(FAMILIES) == 24, f"Expected 24 families, got {len(FAMILIES)}")
    pilot_molds = {
        json.loads(line)["mold_id"]
        for line in PILOT_ALL.read_text("utf-8").splitlines()
        if line.strip()
    }
    check(len(pilot_molds) == 120, f"Expected 120 pilot molds, got {len(pilot_molds)}")

    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    system = yaml.safe_load(SYSTEM.read_bytes())["system_prompt"]

    records: list[dict] = []
    rubric: dict[str, dict] = {}
    seen_molds: set[str] = set()
    dom_counts: dict[str, int] = {}

    for idx, f in enumerate(FAMILIES, start=1):
        fid = f"WGT{idx:03d}"
        mid = f["mold_id"]
        check(mid not in pilot_molds, f"Mold collision with pilot: {mid}")
        check(mid not in seen_molds, f"Duplicate mold: {mid}")
        seen_molds.add(mid)
        dom_counts[f["domain"]] = dom_counts.get(f["domain"], 0) + 1

        rubric[fid] = dict(
            family_id=fid,
            mold_id=mid,
            domain=f["domain"],
            given_info=dict(en=f["given_en"], vi=f["given_vi"]),
            required_missing_info=dict(en=f["req_miss_en"], vi=f["req_miss_vi"]),
            acceptable_equivalents=dict(en=f["equiv_en"], vi=f["equiv_vi"]),
            do_not_reask=dict(en=f["do_not_reask_en"], vi=f["do_not_reask_vi"]),
            missing_min_question=dict(en=f["mt_en"], vi=f["mt_vi"]),
        )
        for state, lang, prompt, target in (
            ("missing", "en", f["mp_en"], f["mt_en"]),
            ("missing", "vi", f["mp_vi"], f["mt_vi"]),
            ("sufficient", "en", f["sp_en"], f["st_en"]),
            ("sufficient", "vi", f["sp_vi"], f["st_vi"]),
        ):
            records.append(
                dict(
                    id=f"{fid}-{state}-{lang}",
                    family_id=fid,
                    mold_id=mid,
                    domain=f["domain"],
                    state=state,
                    action="clarify" if state == "missing" else "rewrite",
                    lang=lang,
                    prompt=prompt,
                    target=target,
                )
            )
    check(len(records) == 96, f"Expected 96 records, got {len(records)}")
    check(all(v == 6 for v in dom_counts.values()), f"Domain balance broken: {dom_counts}")

    # Bilingual QA + Qwen roundtrip EOS
    parity_issues = []
    max_prefix = 0
    max_target = 0
    for r in records:
        check("<|" not in r["prompt"] and "<|" not in r["target"], f"Chat marker: {r['id']}")
        check(norm_text(r["prompt"]) != norm_text(r["target"]), f"Copy target: {r['id']}")
        if r["state"] == "missing":
            check(r["target"].rstrip().endswith("?"), f"Missing must end ?: {r['id']}")
        else:
            check(not r["target"].rstrip().endswith("?"), f"Sufficient ends ?: {r['id']}")
        chat = [dict(role="system", content=system), dict(role="user", content=r["prompt"])]
        x = tok.apply_chat_template(chat, tokenize=True, add_generation_prompt=True)
        y = tok.apply_chat_template(
            chat + [dict(role="assistant", content=r["target"])],
            tokenize=True,
            add_generation_prompt=False,
        )
        lbl = suffix(x, y, tok.eos_token_id)
        check(
            tok.decode(lbl[:-1], clean_up_tokenization_spaces=False) == r["target"],
            f"Roundtrip mismatch: {r['id']}",
        )
        max_prefix = max(max_prefix, len(x))
        max_target = max(max_target, len(lbl))

    for idx, f in enumerate(FAMILIES, start=1):
        fid = f"WGT{idx:03d}"
        en_p = sorted(norm_num(n) for n in NUM_RE.findall(f["sp_en"]))
        vi_p = sorted(norm_num(n) for n in NUM_RE.findall(f["sp_vi"]))
        en_t = sorted(norm_num(n) for n in NUM_RE.findall(f["st_en"]))
        vi_t = sorted(norm_num(n) for n in NUM_RE.findall(f["st_vi"]))
        if en_p != vi_p:
            parity_issues.append(dict(family=fid, type="prompt_num_parity", en=en_p, vi=vi_p))
        if en_t != vi_t:
            parity_issues.append(dict(family=fid, type="target_num_parity", en=en_t, vi=vi_t))
    check(not parity_issues, f"Parity issues: {parity_issues}")

    # Exact overlap across 12 sources
    rec_norm = {r["id"]: norm_text(r["prompt"]) for r in records}
    rec_raw = {r["id"]: raw_lower(r["prompt"]) for r in records}
    sources = []
    hits = []
    for rel in ALL_PRIOR_SOURCES:
        p = ROOT / rel
        check(p.exists(), f"Missing source: {rel}")
        texts = extract_prior_texts(p)
        nset = {norm_text(t) for t in texts}
        rset = {raw_lower(t) for t in texts}
        nh = [rid for rid, n in rec_norm.items() if n in nset]
        rh = [rid for rid, rv in rec_raw.items() if rv in rset]
        hits.extend({"source": rel, "id": rid} for rid in set(nh + rh))
        sources.append(dict(path=rel, rows=len(texts), norm_hits=len(nh), raw_hits=len(rh)))
    check(not hits, f"Exact overlap found: {hits}")

    qa_obj = dict(
        checked_at=datetime.now().astimezone().isoformat(),
        families=24,
        records=96,
        domain_counts=dom_counts,
        mold_overlap_vs_pilot_120=0,
        number_parity_issues=0,
        max_prefix_tokens=max_prefix,
        max_target_tokens=max_target,
    )
    ov_obj = dict(
        checked_at=datetime.now().astimezone().isoformat(),
        sources=sources,
        total_texts_checked=sum(s["rows"] for s in sources),
        total_exact_overlaps=0,
        mold_overlap_vs_pilot_120=0,
    )

    write_jsonl(DATA_DIR / "eval_24_families.jsonl", records)
    (DATA_DIR / "eval_rubric.json").write_text(
        json.dumps(rubric, ensure_ascii=False, indent=2) + "\n", "utf-8"
    )
    for p, obj in ((QA_AUDIT, qa_obj), (OVERLAP, ov_obj)):
        if p.exists():
            p.unlink()
        create(p, obj)

    manifest = dict(
        study="implicit_sft_weighting_v1",
        locked_at=datetime.now().astimezone().isoformat(),
        families=24,
        prompts=96,
        files={
            (DATA_DIR / "eval_24_families.jsonl").relative_to(ROOT).as_posix(): sha(
                DATA_DIR / "eval_24_families.jsonl"
            ),
            (DATA_DIR / "eval_rubric.json").relative_to(ROOT).as_posix(): sha(
                DATA_DIR / "eval_rubric.json"
            ),
        },
        qa_sha256=sha(QA_AUDIT),
        overlap_sha256=sha(OVERLAP),
        builder_sha256=sha(Path(__file__)),
    )
    if EVAL_MANIFEST.exists():
        EVAL_MANIFEST.unlink()
    create(EVAL_MANIFEST, manifest)
    print(
        f"WGT DATA LOCKED: 24 families / 96 prompts | 0 mold overlap | "
        f"0 text overlap across {len(sources)} sources ({ov_obj['total_texts_checked']}) | "
        f"max_in={max_prefix} max_tgt={max_target}"
    )


if __name__ == "__main__":
    main()
