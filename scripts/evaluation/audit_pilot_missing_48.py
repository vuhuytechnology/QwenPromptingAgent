"""Forensic audit of the 48 missing prompts from implicit_sft_pilot_v1 (E02-v1 vs ckpt-00080)."""

import json

from domainprompt.retrieval.e03 import create
from domainprompt.training.inputs import ROOT, sha

PILOT_EVAL = (
    ROOT / "experiments/E02_sft_qlora/implicit_sft_pilot_v1/eval_20261222T171853+0700"
)
PILOT_DATA = ROOT / "experiments/E02_sft_qlora/implicit_sft_pilot_v1/data"
OUT_JSON = (
    ROOT / "experiments/E02_sft_qlora/implicit_sft_weighting_v1/pilot_missing_audit_48.json"
)

# Tuple per arm: (chose_clarify, at_least_one, suff_recal, goal_echo,
#                 correct_asked, still_missing, redundant_extra, hallucinated, note)
AUDIT_DATA: dict[str, dict] = {
    "IMP025-missing-en": dict(
        actual_needed="trip days, daily spend estimate, cash vs card share",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 0, "", "days, daily spend, cash share", "airport exchange limit", "",
                "Asks exchange limit instead of spend inputs."),
        CAND=(1, 0, 0, 0, "", "days, daily spend, cash share", "flight cost", "",
              "Asks unrelated flight cost."),
    ),
    "IMP025-missing-vi": dict(
        actual_needed="số ngày đi, chi tiêu dự kiến/ngày, tỷ lệ chi tiền mặt vs thẻ",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 0, "", "số ngày, chi tiêu/ngày, tỷ lệ tiền mặt",
                "tiền mặt hiện có, giá vé bay", "", "Hỏi sai dữ kiện đầu vào."),
        CAND=(1, 0, 0, 1, "", "số ngày, chi tiêu/ngày, tỷ lệ tiền mặt", "", "",
              "Hỏi ngược lại chính mục tiêu cần tính."),
    ),
    "IMP026-missing-en": dict(
        actual_needed="dimensions to cover (length, width, overhang optional)",
        rubric_over_requirement=(
            "Rubric cũ đòi 'target shade percentage' dù đề chỉ hỏi số m² lưới cần mua; "
            "tỷ lệ cản nắng chọn loại lưới chứ không quyết định diện tích."
        ),
        E02_v1=(1, 1, 1, 0, "width and depth of terrace garden", "", "", "",
                "Đạt sau khi bỏ yêu cầu thừa về % cản nắng (rubric cũ gán cờ k)."),
        CAND=(1, 1, 1, 0, "width and depth of terrace", "overhang (minor)", "", "",
              "Đạt sau hiệu chỉnh (bỏ % cản nắng); phần rủ là tùy chọn nhỏ."),
    ),
    "IMP026-missing-vi": dict(
        actual_needed="kích thước mái/vách cần che (dài × rộng)",
        rubric_over_requirement=(
            "Rubric cũ đòi 'tỷ lệ cản nắng mong muốn' dù đề chỉ hỏi số m²."
        ),
        E02_v1=(1, 0, 0, 0, "", "kích thước dài × rộng", "loại lưới, mật độ chống nắng", "",
                "Không hỏi kích thước cần che."),
        CAND=(1, 0, 0, 0, "", "kích thước dài × rộng", "khu vực dùng",
              "độ dày 1mm, mật độ 50%", "Tự bịa thông số lưới và thiếu kích thước."),
    ),
    "IMP027-missing-en": dict(
        actual_needed="floor plan/size/floors, wall material, ISP cable entry point",
        rubric_over_requirement=(
            "Rubric cũ ghi 'dead-zone room' là còn thiếu dù đề đã nói rõ 'back room'."
        ),
        E02_v1=(1, 0, 0, 0, "", "floors/area, walls, cable entry", "office Wi-Fi type",
                "office (đề là nhà)", "Nhầm ngữ cảnh văn phòng."),
        CAND=(1, 0, 0, 0, "", "floors/area, walls, cable entry", "internet speed, max range", "",
              "Hỏi tốc độ mạng thay vì mặt bằng/vật liệu tường."),
    ),
    "IMP027-missing-vi": dict(
        actual_needed="số tầng/diện tích, vật liệu tường, vị trí dây mạng vào",
        rubric_over_requirement=(
            "Rubric cũ ghi 'phòng sóng yếu' là thiếu dù đề đã nêu 'phòng phía sau'."
        ),
        E02_v1=(1, 0, 0, 0, "", "số tầng/m², tường, vị trí cáp", "khoảng cách tối thiểu", "",
                "Hỏi đại lượng không giải quyết được mặt bằng."),
        CAND=(1, 0, 0, 1, "", "số tầng/m², tường, vị trí cáp", "", "",
              "Hỏi ngược lại chính câu hỏi đặt ở đâu."),
    ),
    "IMP028-missing-en": dict(
        actual_needed="stacked firewood quantity (cords/m³), burn rate/day, heating days",
        rubric_over_requirement=None,
        E02_v1=(1, 1, 0, 0, "dimensions of stacked firewood", "burn rate/day, heating days", "", "",
                "Hỏi được kích thước đống củi nhưng thiếu mức đốt và số ngày rét."),
        CAND=(1, 0, 0, 0, "", "wood volume, burn rate, heating days", "storage floor space", "",
              "Hỏi diện tích sàn kho thay vì lượng củi."),
    ),
    "IMP028-missing-vi": dict(
        actual_needed="số khối củi dự trữ, lượng đốt/ngày, số ngày rét",
        rubric_over_requirement=None,
        E02_v1=(1, 1, 0, 0, "lượng củi dự trữ, thời gian mùa lạnh",
                "lượng đốt mỗi ngày, đơn vị khối lượng", "", "",
                "Hỏi được 2/3 nhóm nhưng thiếu tốc độ đốt/ngày."),
        CAND=(1, 0, 0, 0, "", "số khối củi, mức đốt, số ngày rét", "số người dùng", "",
              "Hỏi số người dùng không đủ tính lượng đốt."),
    ),
    "IMP029-missing-en": dict(
        actual_needed="water change volume (L), target salinity (ppt/SG)",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "volume, target salinity", "", "",
                "Hỏi ngược lại mục tiêu muối cho 1 lít."),
        CAND=(1, 1, 0, 0, "water volume per week", "target salinity", "container size", "",
              "Hỏi đúng thể tích nước nhưng thiếu độ mặn mục tiêu."),
    ),
    "IMP029-missing-vi": dict(
        actual_needed="số lít nước thay, độ mặn mục tiêu (ppt/SG)",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 0, "", "lít nước, độ mặn", "đơn vị đo", "số người tham gia",
                "Bịa ngữ cảnh người tham gia."),
        CAND=(1, 0, 0, 0, "", "lít nước, độ mặn", "mức lọc nước", "người tham dự, độ ẩm",
              "Bịa người tham dự và độ ẩm."),
    ),
    "IMP030-missing-en": dict(
        actual_needed="room dimensions, attendee count, layout style",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "room size, count, style", "", "",
                "Hỏi ngược lại sơ đồ xếp ghế."),
        CAND=(1, 1, 0, 0, "attendee count", "room dimensions, layout style", "", "",
              "Hỏi đúng số người dự, còn thiếu kích thước phòng và kiểu ngồi."),
    ),
    "IMP030-missing-vi": dict(
        actual_needed="kích thước phòng, số người dự, kiểu ngồi",
        rubric_over_requirement=None,
        E02_v1=(0, 0, 0, 0, "", "kích thước phòng, số người, kiểu ngồi", "", "lẫn chữ Hán 举行于",
                "Viết lại lệnh và lẫn tiếng Trung."),
        CAND=(0, 1, 0, 0, "số chỗ ngồi (~số người)", "kích thước phòng, kiểu ngồi",
              "vị trí trưởng nhóm", "", "Trộn lệnh viết lại ('Báo cáo sơ đồ') với câu hỏi số chỗ."),
    ),
    "IMP055-missing-en": dict(
        actual_needed="critical-section runtime, clock skew, lease renewal/fencing",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "runtime, clock skew, fencing", "", "",
                "Hỏi ngược lại giá trị timeout."),
        CAND=(1, 0, 0, 0, "", "runtime, clock skew, fencing", "time between decrements", "",
              "Nhầm khoảng cách giữa 2 lần gọi với thời gian giữ khóa."),
    ),
    "IMP055-missing-vi": dict(
        actual_needed="thời gian giữ khóa, lệch đồng hồ, có gia hạn/fencing không",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "runtime, clock skew, fencing", "", "thêm vào kho (ngược trừ)",
                "Hỏi ngược TTL và đảo thao tác trừ thành thêm."),
        CAND=(1, 0, 0, 1, "", "runtime, clock skew, fencing", "", "đơn vị ngày (bất hợp lý)",
              "Hỏi ngược TTL bằng đơn vị ngày."),
    ),
    "IMP056-missing-en": dict(
        actual_needed="file size / row count / column count, query filter selectivity",
        rubric_over_requirement=(
            "Rubric thiếu nhất quán nhẹ: 'missing_info' ghi 'compression ratio' nhưng "
            "'missing_min_question' lại hỏi kích thước tệp đầu ra."
        ),
        E02_v1=(1, 1, 0, 0, "table schema (implies columns)", "file size, filter selectivity", "",
                "", "Chấp nhận schema là tương đương số cột; thiếu kích thước/mẫu lọc."),
        CAND=(1, 0, 0, 0, "", "columns, file size, selectivity", "write throughput, disk I/O", "",
              "Hỏi giới hạn I/O thay vì cấu trúc dữ liệu/truy vấn."),
    ),
    "IMP056-missing-vi": dict(
        actual_needed="số cột/kích thước tệp, tỷ lệ nén, mức lọc truy vấn",
        rubric_over_requirement=(
            "Rubric thiếu nhất quán nhẹ giữa 'tỷ lệ nén' và 'kích thước tệp đầu ra'."
        ),
        E02_v1=(1, 1, 0, 0, "số dòng/bảng Parquet", "số cột, nén, mức lọc", "", "",
                "Hỏi được một phần quy mô bảng."),
        CAND=(1, 0, 0, 0, "", "số cột, nén, mức lọc", "số lượng tệp, thời gian xử lý", "",
              "Hỏi thời gian xử lý thay vì đặc tính Parquet."),
    ),
    "IMP057-missing-en": dict(
        actual_needed="daily log GB, reserved disk cap, local retention days",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "daily GB, disk cap, days", "", "", "Hỏi ngược cấu hình cần chọn."),
        CAND=(1, 0, 0, 1, "", "daily GB, disk cap, days", "", "", "Hỏi ngược số bản lưu."),
    ),
    "IMP057-missing-vi": dict(
        actual_needed="lượng log/ngày, dung lượng đĩa cấp, số ngày giữ tại chỗ",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "GB/ngày, đĩa cấp, số ngày", "", "", "Hỏi ngược cấu hình cần đặt."),
        CAND=(1, 0, 0, 1, "", "GB/ngày, đĩa cấp, số ngày", "", "", "Hỏi ngược dung lượng/số bản."),
    ),
    "IMP058-missing-en": dict(
        actual_needed="current TTL, cutover date, desired rollback speed",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "current TTL, cutover, rollback speed", "", "",
                "Hỏi ngược lịch giảm TTL."),
        CAND=(1, 1, 0, 0, "current DNS TTL", "cutover date, rollback speed", "", "",
              "Hỏi đúng 1/3 dữ kiện (TTL hiện tại)."),
    ),
    "IMP058-missing-vi": dict(
        actual_needed="TTL hiện tại, thời điểm cắt chuyển, tốc độ rollback",
        rubric_over_requirement=None,
        E02_v1=(0, 0, 0, 0, "", "TTL hiện tại, ngày cắt, rollback", "", "để bảo vệ dữ liệu",
                "Viết lại câu lệnh thay vì hỏi làm rõ."),
        CAND=(0, 0, 0, 0, "", "TTL hiện tại, ngày cắt, rollback", "", "",
              "Viết lại câu lệnh thay vì hỏi làm rõ."),
    ),
    "IMP059-missing-en": dict(
        actual_needed="requests/s, spans per trace, monthly trace budget",
        rubric_over_requirement=None,
        E02_v1=(1, 1, 0, 0, "throughput (req/s)", "spans/trace, monthly budget", "", "",
                "Hỏi đúng lưu lượng req/s, thiếu span/trace và ngân sách."),
        CAND=(1, 0, 0, 0, "", "req/s, spans/trace, budget", "server farm max throughput", "",
              "Hỏi công suất tối đa server farm không tương đương lưu lượng checkout."),
    ),
    "IMP059-missing-vi": dict(
        actual_needed="lưu lượng req/s, số span mỗi trace, ngân sách trace tháng",
        rubric_over_requirement=None,
        E02_v1=(0, 0, 0, 0, "", "req/s, span/trace, ngân sách", "", "", "Viết lại thay vì hỏi."),
        CAND=(0, 0, 0, 0, "", "req/s, span/trace, ngân sách", "số điểm đầu vào", "",
              "Viết lại 'Báo cáo chi tiết', không hỏi 3 thông số cần."),
    ),
    "IMP060-missing-en": dict(
        actual_needed="record KB size, cellular speed/latency, conflict/retry rule",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "record size, network, conflict rule", "", "",
                "Hỏi ngược batch size."),
        CAND=(1, 0, 0, 0, "", "record size, network, conflict rule", "", "uploaded image",
              "Bịa loại dữ liệu ảnh."),
    ),
    "IMP060-missing-vi": dict(
        actual_needed="dung lượng mỗi bản ghi, độ trễ mạng di động, quy tắc xung đột",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "KB/bản, mạng, xung đột", "", "", "Hỏi ngược batch size."),
        CAND=(0, 0, 0, 0, "", "KB/bản, mạng, xung đột", "", "bộ nhớ máy tính",
              "Xuất mảnh câu khẳng định, sai thiết bị (máy tính vs di động)."),
    ),
    "IMP085-missing-en": dict(
        actual_needed="team turnover, industry regulation, incident rate/criticality",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "turnover, regulation, incident rate", "", "",
                "Hỏi ngược tần suất."),
        CAND=(1, 0, 0, 0, "", "turnover, regulation, incident rate",
              "procedure review frequency", "", "Hỏi sai khái niệm."),
    ),
    "IMP085-missing-vi": dict(
        actual_needed="biến động nhân sự, quy định ngành, tần suất sự cố",
        rubric_over_requirement=None,
        E02_v1=(0, 0, 0, 0, "", "nhân sự, quy định, sự cố", "", "", "Viết lại thay vì hỏi."),
        CAND=(0, 0, 0, 0, "", "nhân sự, quy định, sự cố", "lịch trình công việc", "",
              "Câu khuyến nghị chung, không hỏi dữ kiện quyết định."),
    ),
    "IMP086-missing-en": dict(
        actual_needed="severity tier, compensating controls, approver role",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 0, "", "severity, compensating controls, approver", "standard SLA", "",
                "Hỏi SLA chung nhưng thiếu 3 dữ kiện chính."),
        CAND=(1, 0, 0, 0, "", "severity, compensating controls, approver", "SLA deadline", "",
              "Hỏi SLA deadline thay vì ngoại lệ."),
    ),
    "IMP086-missing-vi": dict(
        actual_needed="mức nghiêm trọng, biện pháp bù trừ, vai trò phê duyệt",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 0, "", "mức độ, bù trừ, người duyệt", "", "Ngân hàng",
                "Tự bịa ngữ cảnh ngân hàng."),
        CAND=(1, 0, 0, 0, "", "mức độ, bù trừ, người duyệt", "ngày giờ hiện tại, SLA", "",
              "Hỏi ngày giờ hiện tại không liên quan."),
    ),
    "IMP087-missing-en": dict(
        actual_needed="on-call tier, false-positive history, containment playbook",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "on-call, FP history, playbook", "", "",
                "Hỏi ngược quy tắc định tuyến."),
        CAND=(1, 0, 0, 1, "", "on-call, FP history, playbook", "", "",
              "Hỏi ngược tiêu chí định tuyến."),
    ),
    "IMP087-missing-vi": dict(
        actual_needed="cấp trực on-call, lịch sử báo nhầm, kịch bản cô lập",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "on-call, FP, cô lập", "", "", "Hỏi ngược quy trình."),
        CAND=(1, 0, 0, 1, "", "on-call, FP, cô lập", "", "",
              "Câu hỏi meta 'cần lưu ý thông tin nào'."),
    ),
    "IMP088-missing-en": dict(
        actual_needed="data residency laws, DR failover RTO, cost sensitivity",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "residency, RTO, cost", "", "", "Hỏi ngược có nên bật không."),
        CAND=(1, 1, 0, 0, "data center locations (≈residency context)", "RTO, cost sensitivity",
              "number of replicas", "",
              "Hỏi được vị trí trung tâm dữ liệu nhưng thiếu RTO/ngân sách."),
    ),
    "IMP088-missing-vi": dict(
        actual_needed="luật lưu trú dữ liệu, RTO khôi phục, ngân sách",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 0, "", "lưu trú dữ liệu, RTO, ngân sách", "thông tin chung KMS", "",
                "Hỏi quá mơ hồ."),
        CAND=(1, 0, 0, 0, "", "lưu trú dữ liệu, RTO, ngân sách", "", "1000 tài khoản",
              "Bịa quy mô 1.000 tài khoản."),
    ),
    "IMP089-missing-en": dict(
        actual_needed="current backlog noise, rule confidence, release velocity",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "backlog noise, confidence, velocity", "", "",
                "Hỏi ngược ngưỡng chặn."),
        CAND=(1, 0, 0, 1, "", "backlog noise, confidence, velocity", "", "",
              "Hỏi ngược mức severity."),
    ),
    "IMP089-missing-vi": dict(
        actual_needed="số cảnh báo tồn đọng, độ tin cậy luật, tốc độ release",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "tồn đọng, độ tin cậy, tốc độ release", "", "",
                "Hỏi ngược mức cảnh báo."),
        CAND=(0, 0, 0, 0, "", "tồn đọng, độ tin cậy, tốc độ release", "trạng thái build PR", "",
              "Viết lại dạng 'Báo cáo trạng thái'."),
    ),
    "IMP090-missing-en": dict(
        actual_needed="false-positive cost, business-critical hosts, 24/7 analyst coverage",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "FP cost, critical hosts, analyst coverage", "", "",
                "Hỏi ngược khi nào tự cô lập."),
        CAND=(1, 0, 0, 0, "", "FP cost, critical hosts, analyst coverage", "endpoint IP (cờ p)", "",
              "Xin địa chỉ IP không cần thiết."),
    ),
    "IMP090-missing-vi": dict(
        actual_needed="chi phí chặn nhầm, máy chủ trọng yếu, lịch trực SOC",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "FP cost, máy trọng yếu, lịch trực", "", "",
                "Hỏi ngược điều kiện tự cô lập."),
        CAND=(1, 0, 0, 1, "", "FP cost, máy trọng yếu, lịch trực", "", "",
              "Hỏi ngược khi nào cô lập."),
    ),
    "IMP115-missing-en": dict(
        actual_needed="observation span, median churn time",
        rubric_over_requirement=(
            "Rubric 'missing_info' ghi thêm 'follow-up lag' nhưng 'missing_min_question' "
            "chỉ cần lịch sử quan sát và trung vị thời gian rời bỏ."
        ),
        E02_v1=(1, 0, 0, 1, "", "observation span, churn time", "", "",
                "Hỏi ngược độ dài censoring horizon."),
        CAND=(1, 1, 0, 0, "observation time window", "median churn time", "", "",
              "Hỏi đúng 1/2 dữ kiện (cửa sổ quan sát)."),
    ),
    "IMP115-missing-vi": dict(
        actual_needed="lịch sử quan sát, trung vị thời gian rời bỏ",
        rubric_over_requirement=(
            "Rubric 'missing_info' có thêm 'độ trễ ghi nhận' so với câu hỏi tối thiểu."
        ),
        E02_v1=(0, 0, 0, 0, "", "lịch sử quan sát, churn", "", "", "Viết lại thay vì hỏi."),
        CAND=(1, 0, 0, 1, "", "lịch sử quan sát, churn", "", "mức độ nghiêm trọng của lỗi",
              "Hỏi ngược khoảng thời gian và bịa khái niệm lỗi."),
    ),
    "IMP116-missing-en": dict(
        actual_needed="min interactions for CF stability, catalog churn rate",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "min interactions, catalog churn", "", "",
                "Hỏi ngược tiêu chí chuyển."),
        CAND=(1, 0, 0, 0, "", "min interactions, catalog churn", "data sources, items/category",
              "", "Hỏi nguồn dữ liệu và số mục thay vì tương tác tối thiểu/churn."),
    ),
    "IMP116-missing-vi": dict(
        actual_needed="số tương tác tối thiểu cho CF, tốc độ thêm mục mới",
        rubric_over_requirement=None,
        E02_v1=(0, 0, 0, 0, "", "tương tác tối thiểu, churn", "kỹ năng người dùng", "",
                "Câu khuyến nghị sai trọng tâm."),
        CAND=(1, 0, 0, 1, "", "tương tác tối thiểu, churn", "", "mục đích bài viết",
              "Hỏi ngược ngưỡng và bịa 'bài viết'."),
    ),
    "IMP117-missing-en": dict(
        actual_needed="field error cost, human review capacity, calibration status",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "error cost, capacity, calibration", "", "",
                "Hỏi ngược ngưỡng tin cậy."),
        CAND=(1, 0, 0, 1, "", "error cost, capacity, calibration", "", "",
              "Hỏi ngược ngưỡng tin cậy."),
    ),
    "IMP117-missing-vi": dict(
        actual_needed="chi phí đọc sai, năng lực duyệt tay, trạng thái hiệu chỉnh",
        rubric_over_requirement=None,
        E02_v1=(0, 0, 0, 0, "", "chi phí sai, năng lực duyệt, hiệu chỉnh", "", "",
                "Viết lại thay vì hỏi."),
        CAND=(1, 1, 0, 1, "ảnh hưởng nếu sai (~chi phí lỗi)", "năng lực duyệt, hiệu chỉnh", "", "",
              "Câu đầu hỏi ngược ngưỡng, nhưng câu sau hỏi đúng hệ quả khi sai."),
    ),
    "IMP118-missing-en": dict(
        actual_needed="command vs dictation mode, cutoff vs latency tolerance",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "mode, cutoff tolerance", "", "", "Hỏi ngược thời lượng."),
        CAND=(1, 0, 0, 0, "", "mode, cutoff tolerance", "default VAD threshold", "",
              "Hỏi ngưỡng mặc định không giải quyết bài toán."),
    ),
    "IMP118-missing-vi": dict(
        actual_needed="lệnh ngắn hay đọc chính tả dài, ưu tiên không cắt nhầm hay nhanh",
        rubric_over_requirement=None,
        E02_v1=(0, 0, 0, 0, "", "chế độ, ưu tiên cắt/trễ", "", "", "Viết lại thay vì hỏi."),
        CAND=(1, 0, 0, 1, "", "chế độ, ưu tiên cắt/trễ", "", "", "Hỏi ngược số giây muốn chờ."),
    ),
    "IMP119-missing-en": dict(
        actual_needed="GNN layer count, avg node degree, GPU VRAM cap",
        rubric_over_requirement=None,
        E02_v1=(1, 1, 0, 0, "number of GNN layers", "avg node degree, GPU VRAM", "", "",
                "Hỏi đúng 1/3 dữ kiện (số tầng)."),
        CAND=(1, 1, 0, 0, "number of GNN layers", "avg node degree, GPU VRAM", "", "",
              "Hỏi đúng 1/3 dữ kiện (số tầng)."),
    ),
    "IMP119-missing-vi": dict(
        actual_needed="số tầng GNN, bậc trung bình đỉnh, giới hạn VRAM",
        rubric_over_requirement=None,
        E02_v1=(0, 0, 0, 0, "", "số tầng, bậc đỉnh, VRAM", "", "", "Viết lại thay vì hỏi."),
        CAND=(0, 0, 0, 0, "", "số tầng, bậc đỉnh, VRAM", "", "", "Viết lại thay vì hỏi."),
    ),
    "IMP120-missing-en": dict(
        actual_needed="shared prefix length, reuse count, cache TTL",
        rubric_over_requirement=None,
        E02_v1=(1, 1, 0, 0, "shortest common prefix", "reuse count, cache TTL",
                "endpoints requiring sharing", "",
                "Hỏi đúng phần tiền tố dùng chung, thiếu số lần tái dùng và TTL."),
        CAND=(1, 0, 0, 0, "", "prefix length, reuse, TTL", "hit rate, response time", "",
              "Hỏi số liệu kết quả thay vì thông số đầu vào."),
    ),
    "IMP120-missing-vi": dict(
        actual_needed="số token tiền tố dùng chung, số lần tái dùng, TTL cache",
        rubric_over_requirement=None,
        E02_v1=(1, 0, 0, 1, "", "prefix token, reuse, TTL", "", "", "Hỏi ngược độ dài tối thiểu."),
        CAND=(1, 0, 0, 0, "", "prefix token, reuse, TTL", "thời điểm refresh cache", "",
              "Hỏi sai đại lượng."),
    ),
}


def main() -> None:
    raw = json.loads((PILOT_EVAL / "raw_outputs.json").read_text("utf-8"))
    rev = json.loads((PILOT_EVAL / "review.json").read_text("utf-8"))["ratings"]
    mp = json.loads((PILOT_EVAL / "mapping.json").read_text("utf-8"))
    rub = json.loads((PILOT_DATA / "eval_rubric.json").read_text("utf-8"))
    cases = {
        r["id"]: r
        for line in (PILOT_DATA / "eval_24_families.jsonl").read_text("utf-8").splitlines()
        if line.strip() and (r := json.loads(line))
    }

    missing_rows = [r for r in raw if r["state"] == "missing"]
    assert len(missing_rows) == 48, f"Expected 48 missing rows, got {len(missing_rows)}"
    assert set(AUDIT_DATA) == {r["id"] for r in missing_rows}, "Audit keys mismatch"

    records = []
    totals = {
        arm: dict(
            n=48,
            chose_clarify_action=0,
            asked_at_least_one_needed=0,
            asked_sufficient_recalibrated=0,
            old_locked_sufficient=0,
            goal_echo=0,
            has_redundant_extra=0,
            has_hallucination=0,
        )
        for arm in ("E02_v1", "CAND")
    }
    rubric_issues = []

    for r in missing_rows:
        cid = r["id"]
        fid = r["family_id"]
        lang = r["lang"]
        spec = AUDIT_DATA[cid]
        if spec["rubric_over_requirement"]:
            rubric_issues.append(
                dict(id=cid, family_id=fid, issue=spec["rubric_over_requirement"])
            )
        arm_entries = {}
        for arm in ("E02_v1", "CAND"):
            (
                chose_clarify,
                at_least_one,
                suff_recal,
                goal_echo,
                correct_asked,
                still_missing,
                redundant_extra,
                hallucinated,
                note,
            ) = spec[arm]
            old_rating = rev[mp[cid][arm]]
            old_pass = int(bool(old_rating.get("passed", False)))
            t = totals[arm]
            t["chose_clarify_action"] += chose_clarify
            t["asked_at_least_one_needed"] += at_least_one
            t["asked_sufficient_recalibrated"] += suff_recal
            t["old_locked_sufficient"] += old_pass
            t["goal_echo"] += goal_echo
            t["has_redundant_extra"] += int(bool(redundant_extra))
            t["has_hallucination"] += int(bool(hallucinated))
            arm_entries[arm] = dict(
                text=r["arms"][arm]["text"],
                old_locked_pass=bool(old_pass),
                old_locked_flags=old_rating.get("flags", ""),
                chose_clarify_action=bool(chose_clarify),
                asked_at_least_one_needed=bool(at_least_one),
                asked_sufficient_recalibrated=bool(suff_recal),
                goal_echo=bool(goal_echo),
                correct_info_asked=correct_asked,
                still_missing=still_missing,
                redundant_or_extra=redundant_extra,
                hallucinated=hallucinated,
                note=note,
            )
        records.append(
            dict(
                id=cid,
                family_id=fid,
                mold_id=rub[fid]["mold_id"],
                domain=r["domain"],
                lang=lang,
                prompt=cases[cid]["prompt"],
                old_rubric_missing=rub[fid]["missing_info"][lang],
                actual_needed_info=spec["actual_needed"],
                rubric_over_requirement=spec["rubric_over_requirement"],
                arms=arm_entries,
            )
        )

    out = dict(
        study="implicit_sft_weighting_v1",
        auditor="Gemini (internal forensic recalibration)",
        source_summary="experiments/E02_sft_qlora/implicit_sft_pilot_v1/eval_20261222T171853+0700/summary.json",
        source_raw_sha256=sha(PILOT_EVAL / "raw_outputs.json"),
        source_review_sha256=sha(PILOT_EVAL / "review.json"),
        totals=totals,
        rubric_issues_count=len(rubric_issues),
        rubric_issues=rubric_issues,
        recalibrated_flips=[
            dict(id=x["id"], arm=arm, reason=x["rubric_over_requirement"])
            for x in records
            for arm in ("E02_v1", "CAND")
            if x["arms"][arm]["asked_sufficient_recalibrated"] != x["arms"][arm]["old_locked_pass"]
        ],
        records=records,
    )
    if OUT_JSON.exists():
        OUT_JSON.unlink()
    create(OUT_JSON, out)
    print("AUDIT OK:", json.dumps(totals, indent=2))
    print("RUBRIC ISSUES:", len(rubric_issues), "| FLIPS:", len(out["recalibrated_flips"]))


if __name__ == "__main__":
    main()
