# DAT Engineering Intelligence V3.0 — Hợp đồng dữ liệu

## Phạm vi
Python 3.10+; CLI offline. Bốn chế độ normalize, compare, screen, match. Đây là screening engine tối thiểu, không phải engine sizing motor, load/thermal sizing, simulation, firmware migration, CAD collision check hay safety certification. Không có mạng, tự ghi KB, thay đổi DB hay sinh dữ liệu hãng. Không tự xếp hạng tối ưu giá, hiệu suất, vòng đời. Các profile là mặc định thiết kế bảo thủ của DAT, không phải tiêu chuẩn của hãng hay danh sách điều kiện đủ để lắp đặt.

## Đầu vào
`--records`: JSON object `{"records":[...]}` đúng cấu trúc output `dat_pdf_sku.py lookup` V2.5. Gộp mảng từ nhiều truy vấn khi so sánh nhiều hãng. Identity đủ 9 trường: manufacturer, category, series, sku, revision_context, region, duty, voltage_class, frame. Category VFD/PLC/HMI/SERVO. Các trường định danh chính không được unknown; duty/voltage_class/frame của VFD/SERVO phải rõ, các loại còn lại chỉ dùng N/A khi thật sự không áp dụng. So khớp exact sau Unicode NFC/chuẩn whitespace; không fuzzy matching, không tự đổi tên model. Không ghép revision/duty/voltage/frame để bù thiếu thông số. Mỗi fact: field_id, raw_value (string), unit (string), condition (string mô tả chính xác cùng điều kiện), page (physical PDF page 1-based), evidence_text, review_state, source_sha256, source_title, source_revision, source_url, reviewer, reviewed_on. ID nguồn và các metadata còn lại được giữ nếu có. `REVIEWED` là attestation nhập từ V2.5, không phải xác minh độc lập hoặc chữ ký số. V3.0 kiểm tra hash dạng 64 ký tự hex, trang, metadata, SKU và giá trị xuất hiện nguyên dạng trong bằng chứng; không tự đọc lại PDF hoặc xác thực danh tính reviewer. Cần mở nguồn thật trước khi kết luận. CANDIDATE/SUPERSEDED/CONFLICT không đủ căn cứ; mâu thuẫn giữa các giá trị đang hiệu lực chặn trường đó. Không tự bỏ mâu thuẫn vì ưu tiên hãng. Trùng cùng giá trị chuẩn hóa không phải bằng chứng độc lập.

## Chuẩn hóa
Chỉ nhận scalar số thập phân với dấu chấm (tối đa 18 chữ số), không nhóm hàng nghìn, không exponent, range, ±, min/max, danh sách hoặc biểu thức. Đơn vị phân biệt chữ hoa/thường. Các nhóm: V/mV/kV, A/mA/kA, W/kW/MW, Hz/kHz, mm/cm/m/in, kg/g, s/ms/min/h, N·m/Nm/N*m, rpm/r/min, %, count/pcs, phase, B/kB/MB/KiB/MiB, pulse/rev/ppr, bit, °C, đơn vị rỗng. Chỉ đổi trong cùng nhóm; không đổi HP, °F, bit sang ppr, hoặc suy ra memory semantics. Các trường định lượng có mapping dimension cố định khi đã biết; nếu không phù hợp trả UNKNOWN/BLOCKED. Count/phase/byte/bit/pulse nguyên, không chấp nhận negative capacity. Raw value không được sửa. Phần trăm chênh lệch chỉ với baseline dương, không °C; làm tròn 4 chữ số thập phân. Không suy ra "tốt hơn" từ dấu chênh lệch.

## Profile tối thiểu
| Category | Điều kiện sàng lọc bắt buộc |
|---|---|
| VFD | supply_voltage eq, supply_phase eq, output_current min, overload_percent min, overload_duration min, overload_cycle eq, motor_types text_eq, operating_modes text_eq |
| PLC | supply_voltage eq, digital_inputs min, digital_outputs min, program_memory min, data_memory min, signal_levels text_eq, protocols text_eq |
| HMI | supply_voltage eq, display_size eq, cutout_width eq, cutout_height eq, resolution text_eq, plc_drivers text_eq |
| SERVO | supply_voltage eq, rated_current min, rated_torque min, peak_torque min, rated_speed min, feedback_resolution eq, motor_drive_pairing text_eq, encoder_feedback text_eq |

Đây là profile bảo thủ. Không parse danh sách khả năng, không tự suy tập con, không đồng nhất điện áp định mức với dải điện áp cho phép, không đồng nhất bit/ppr hoặc tên giao thức. `text_eq` là exact literal, không phải chứng minh tương thích ngữ nghĩa. Overload percent/duration/cycle chỉ so khi cùng điều kiện (nhiệt độ, tần suất, duty, derating và định nghĩa phần trăm); không suy từ riêng một điểm overload. Điều kiện không khớp hoặc không biểu diễn scalar đúng => INSUFFICIENT. Các ứng dụng có yêu cầu khác cần bổ sung rõ ràng; profile tối thiểu không phải hồ sơ site đầy đủ.

## Request JSON
`normalize`: `{"value":"22","unit":"kW","field_id":"rated_power"}`; không cần --records. Output chuẩn hóa không có nghĩa verified.

`screen`: category, context (region/duty/voltage_class), requirements (list). Mỗi requirement có field_id, operator min/max/eq/text_eq, value (string), unit, condition. Field thuộc profile phải dùng đúng operator; không đổi min thành max để ép pass. Có thể thêm field khác, nhiều điều kiện khác nhau; duplicate cùng field+condition bị từ chối. Optional preferred_manufacturer chỉ ảnh hưởng thứ tự trong cùng status. Các ứng viên khác context bị loại khỏi danh sách, đếm excluded; không coi excluded là không tương thích tuyệt đối.

`match`: reference (đủ identity), candidates (list identity, nếu thiếu thì dùng các identity trong records), conditions (map field_id -> exact condition), preferred_manufacturer (optional). So rating reference → candidate; ngược lại chạy request riêng. Khác category là fail screening; khác region/duty/voltage hoặc thiếu context/nguồn là unknown. Không tự ép một SKU sang frame khác; mechanical vẫn phải review. Reference rating chỉ là một giả thiết bảo thủ, không phải tải thực tế. Không dùng match thay sizing theo yêu cầu vận hành.

`compare`: a, b (identity), fields (list object field_id + condition). Chỉ phép tính số cho hai SKU cùng category, region, duty, voltage_class; giữ hai revision/frame riêng và hiển thị cả hai. Giá trị không đủ nguồn hoặc khác điều kiện/đơn vị => UNKNOWN. Δ = B−A; % = Δ/A×100 chỉ khi có nghĩa.

## Output & báo cáo
`SCREEN_PASS`: tất cả yêu cầu khai báo và profile tối thiểu đạt, không đảm bảo các cổng khác. `FAIL_REQUIREMENT`: ít nhất một điều kiện sàng lọc có căn cứ không đạt. `INSUFFICIENT`: thiếu/khác context/thiếu REVIEWED hoặc xung đột, không tự coi là FAIL. Khi có cả fail và unknown, status fail cho cấu hình đang xét, giữ toàn bộ chi tiết unknown. Không xuất DIRECT/COMPLETE từ V3.0; `decision=NOT_A_REPLACEMENT_APPROVAL`. Tất cả manual_gates (13 VFD, 14 PLC, 14 HMI, 16 SERVO) giữ UNKNOWN cho đến quy trình riêng V2.2. Coverage PARTIAL_OR_UNKNOWN kể cả mọi ứng viên đã biết đạt. Không coi zero results là hãng không có model.

Không sửa schema/report lock của V2.6.1. Đưa bảng tính/điều kiện/nguồn đã kiểm tra vào report sections tương ứng, giữ output JSON riêng. Không gán gate PASS chỉ từ screening pass, không ghi nguồn giả. Dùng V2.2 và Report Runtime V2.6.1 cho mọi PDF chính thức. Không công bố dữ liệu khách hàng/DB lên GitHub Public. Gọi CLI với output mới, không ghi đè. Mọi fixture TEST là giả lập, tuyệt đối không nhập KB thực.

## HTML Review từ cùng dữ liệu báo cáo
Sau khi `dat_runtime.py prepare` thành công, có thể gọi `python skills/dat-engineering-intelligence/scripts/dat_report_html.py --package . --data report.json --run new-report-run --out DAT_report_REVIEW.html`. Renderer kiểm tra hash PDF, log, preview, resource và snapshot JSON/drawings khớp lần prepare; gọi lại validator V2.2, render đủ 20 mục, bảng, nguồn, hình gốc và logo. HTML offline, escape nội dung, không script hoặc remote assets; chỉ là bản review chưa phê duyệt, không phải PDF nghiệm thu hay bằng chứng kiểm tra trực quan. Giữ file report.json gốc và output JSON V3.0 cạnh hồ sơ, không ghi đè. Nếu HTML lỗi, báo rõ, không thay đổi file PDF.
