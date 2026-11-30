# DAT V2.2 Stability Update — hợp đồng bổ sung

Áp dụng cùng JSON schema V2.1. Không bỏ 20 mục, logo, template, hoặc nhóm thông số đã yêu cầu. Mọi dữ liệu cũ phải được rà lại trước phát hành; không tự chuyển gate cũ thành PASS.

## 1. Replacement gates có ID
- `direction` dùng đúng ID sản phẩm dạng `A -> B` (ASCII, khoảng trắng hai bên mũi tên). ID sản phẩm không chứa khoảng trắng. COMPARE đánh giá mọi cặp có hướng; REPLACE chỉ theo chiều người dùng yêu cầu. Không dùng nhãn thương mại làm ID nếu chứa khoảng trắng.
- `requirement` bắt đầu bằng `[GATE_ID] `, theo sau là mô tả cụ thể; mỗi gate ID duy nhất theo chiều. Dùng toàn bộ nhóm chung và nhóm chuyên ngành của hai thiết bị. Không gộp nhiều gate dưới một ID.
- `evidence` cho PASS/FAIL/CONDITIONAL/NOT_APPLICABLE có nguồn đã đọc và locator đúng nội dung cho cả hai hãng/sản phẩm; `manufacturer` nguồn và sản phẩm phải nhất quán, và source_id phải liên kết với dữ liệu variant/branch/field của từng sản phẩm. Với cùng hãng, xác minh riêng mã/revision của mỗi model bằng tay; validator không đọc được ý nghĩa trang. Không dùng tài liệu thứ cấp duy nhất để xác nhận quyết định kỹ thuật. Tài liệu người dùng đưa vào phải đối chiếu nguồn gốc; không tự nhận là chính hãng.
- UNKNOWN ghi thiếu gì; NOT_APPLICABLE có lý do rõ và bằng chứng. Không miễn SUPPLY/RATING/MECHANICAL/SAFETY khi kết luận DIRECT; điều kiện không có yêu cầu riêng vẫn phải đánh giá và ghi bằng chứng. FAIL/CONDITIONAL phải có hành động hoặc giới hạn cụ thể.

### Gate chung (10)
| ID | Nội dung |
|---|---|
| SUPPLY | Nguồn, điện áp, pha, tần số, cấp bảo vệ điện |
| RATING | Dòng/công suất/định mức, điều kiện tải |
| CONTROL | Chế độ, thuật toán điều khiển, tính năng bắt buộc |
| IO | Terminal, mức tín hiệu, sơ đồ dây |
| COMMUNICATION | Giao thức, role, mapping, giới hạn |
| SAFETY | Liên động, chức năng an toàn, chứng nhận liên quan |
| MECHANICAL | Kích thước, lỗ bắt, kiểu lắp, clearance |
| ENVIRONMENT | Nhiệt độ, IP, derating, độ cao |
| OPTIONS | Option/phụ kiện/firmware/license cần thiết |
| COMMISSIONING | Chuyển đổi tham số/phần mềm, điều kiện nghiệm thu |

### Gate bổ sung
| Category | ID bổ sung |
|---|---|
| VFD | DUTY_OVERLOAD, MOTOR_TYPE, BRAKING |
| PLC | CPU_MEMORY, EXPANSION, MOTION, PROGRAM_MIGRATION |
| HMI | DISPLAY_CUTOUT, PLC_DRIVER, PROJECT_MIGRATION, LICENSE |
| SERVO | MOTOR_DRIVE_PAIRING, FEEDBACK, CABLE_PINOUT, TORQUE_SPEED, INERTIA, BRAKING |
| OTHER | APPLICATION_REQUIREMENTS |

## 2. Kết luận
- DIRECT: scope=SKU, mỗi sản phẩm là SKU xác định, đúng một variant/điều kiện định mức mỗi phía; đủ gate PASS/NOT_APPLICABLE có căn cứ hai phía; không có dữ liệu bắt buộc chưa xác minh. Không dùng DIRECT cho cả Series hay nhiều variant; lập đánh giá SKU riêng nếu cần. Không phát hành DIRECT cấp SITE bằng schema hiện tại; site cần xác nhận hiện trường riêng, không tự chứng nhận.
- CONDITIONAL: đủ gate được đánh giá, ít nhất một CONDITIONAL có điều kiện kiểm tra xác định được, không FAIL.
- RETROFIT: đủ gate được đánh giá, ít nhất một FAIL/CONDITIONAL và giải pháp cải tạo có căn cứ; không xác nhận thay trực tiếp.
- INCOMPATIBLE: có ít nhất một FAIL bắt buộc, ghi căn cứ và phạm vi. Nếu các gate khác chưa xác minh, trình bày riêng điểm không tương thích đã chứng minh và giữ quyết định tổng thể INSUFFICIENT/DRAFT cho đến khi đủ hồ sơ theo logic V2.2.
- INSUFFICIENT: thiếu gate, nguồn, dữ liệu SKU hoặc điều kiện quyết định; DRAFT ghi giới hạn. Không biến DRAFT thành đường vòng cho kết luận chưa đủ căn cứ. Các gate là kiểm tra cấu trúc, không xác nhận đúng/sai nội dung tài liệu.

## 3. Phạm vi SKU và evidence
- Đối chiếu từng bảng hãng độc lập với danh sách SKU đã trích; mã, điện áp, duty, frame và revision. Không để bản sao cùng SKU/duty/frame làm tăng coverage.
- Mọi field bắt buộc trong `detail-fields.json` theo từng variant cần trạng thái đã xác minh và nguồn checked thuộc đúng hãng, hoặc NOT_APPLICABLE có lý do cụ thể và nguồn. USER_SUPPLIED/NOT_FOUND/CONFLICT/UNVERIFIED_EXTRACTION không đủ để phát hành COMPLETE cho field bắt buộc. Trường `sku_equivalence` phải có dòng thể hiện SKU, dù phía kia không có đối ứng. Không tự lấp field bằng N/A để qua validator.
- Mọi số liệu cùng variant + field + điều kiện phải nhất quán; tách duty, nhiệt độ, firmware và chế độ khi có điều kiện khác nhau. Nếu mâu thuẫn thật, ghi CONFLICT và hạ DRAFT.
- Dữ liệu nhiều Series: inventory độc lập; chia lô theo model/voltage/duty; hợp nhất ID duy nhất; đối chiếu số SKU từng nhánh, ghi phần thiếu; validate báo cáo hợp nhất. Không công bố đã hoàn thành nếu chưa có tất cả nhánh.

## 4. CLI và artifact
Dùng `scripts/dat_engine_v22.py` là entrypoint có cổng kiểm tra V2.2; `scripts/dat_engine.py` là backend V2.1.1 giữ nguyên, không gọi riêng cho báo cáo/kết luận V2.2 (chạy trực tiếp sẽ bỏ qua guard). Không gọi lại script cũ để lách lỗi. `preflight` chỉ xác nhận tài nguyên truy cập được, dependency và font; không phải kiểm thử ChatGPT. `report`/`excel` ghi file tạm cùng thư mục, chỉ chuyển sang tên đích nếu thành công. Kiểm tra PDF có tiêu đề 20 mục và mã/SKU; đó chỉ là kiểm tra marker, vẫn cần đối chiếu toàn bảng với JSON và render các trang có bản vẽ/bảng dài. Chỉ giao tệp mới thành công; không giao file cũ nếu lượt xuất hiện tại lỗi.

## 5. Fallback và nghiệm thu
Nếu không chạy được wrapper, thử lấy đúng file package qua quyền đã cấp; không tự tái tạo logo hay mã nguồn từ suy đoán. Nếu chỉ có công cụ artifact, xuất DRAFT ghi rõ kiểm tra thủ công; không claim đã chạy validator. Nếu không thể xuất file, giao nội dung có căn cứ + JSON nếu tạo được, nói rõ blocker. Khi chuyển host, chạy `preflight`, `test` (legacy + stability) rồi thử báo cáo thực với manual hãng và kiểm tra trực quan. Không tự tải dữ liệu mật ra server.

V3.1.1: cổng MECHANICAL và coverage số liệu kích thước giữ nguyên; không yêu cầu ảnh/bản vẽ. Quy tắc V3.1.1 của skill điều phối ưu tiên.
