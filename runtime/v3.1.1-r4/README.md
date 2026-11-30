# DAT Product Research Runtime — V3.1.1 R4

Bộ thực thi độc lập trích từ gói R4 ONE INSTALL. Không phải plugin cài đặt. Không cần MCP, Render hay API Key. Giữ nguyên các byte của Engine, schema, session manifest và logo DAT mới từ gói nguồn. Không chứa các bản sao recovery, manifest cài plugin hay log kiểm thử lịch sử. Knowledge Base rev 1.2.0 chứa 3 fact CANDIDATE, 0 SKU REVIEWED. Logo cũ và DOCX mẫu gốc không có trong gói nguồn; template báo cáo Python được giữ nguyên.

## Kiểm tra tải từ GitHub
Đăng file ZIP nguyên trạng dưới dạng Release asset (không giải nén). Ghim SHA-256 ZIP từ file checksum bên ngoài được cấp cùng bộ. Chỉ dùng nguồn do quản trị viên DAT xác nhận; không thực thi khi hash khác hoặc chỉ đọc được nội dung đã rút gọn. Cần công cụ được host cấp phép chuyển file ZIP thực vào Python; việc đọc URL không chứng minh có file trong executor. Không tìm cách vượt giới hạn host.

## Chạy trong môi trường đã có Python 3.10+ và dependencies
- Preflight: `python DAT_Product_Research_Runtime_V3.1.1_R4.zip --out dat-preflight-new`
- Engineering smoke: tạo `jobs.json` từ `smoke-jobs.json` (fixture), sau đó chạy `python DAT_Product_Research_Runtime_V3.1.1_R4.zip --out dat-smoke-new --jobs jobs.json`.
- Nghiên cứu thật: `python DAT_Product_Research_Runtime_V3.1.1_R4.zip --out dat-run-new --report report.json --inventory inventory.json --jobs jobs.json`.
- Mỗi lần phải dùng thư mục output chưa tồn tại. Xem `session-result.json`, `preflight.log`, kết quả từng job, PDF/Excel (nếu đã tạo). Dữ liệu thật phải theo schema/contract, không dùng fixture làm thông số sản phẩm.
- Nếu giải nén an toàn vào thư mục riêng: `python skills/dat-acceptance-testing/scripts/dat_acceptance.py --package . --out acceptance-new --stress`. Không dùng test lịch sử làm kết quả lần chạy mới.
- Runtime không tự tải thư viện. `requirements.txt` ghi các dependency tối thiểu. Chỉ cài trong môi trường có quyền phù hợp.

Manifest `runtime-distribution.json` kiểm tra các tệp đóng gói, `session-manifest.json` và `runtime-lock.json` là khóa nội bộ của engine. Xác minh SHA-256 của ZIP bên ngoài trước khi chạy bất kỳ mã nào. Đọc `skills/dat-report-runtime/references/session-guide.md` để biết cấu trúc input/output; các mô tả R2 trong runtime là lịch sử kế thừa, không phải yêu cầu upload ZIP cài đặt.

Runtime PASS không chứng minh toàn Series đầy đủ, không phải phê duyệt thay thế 1:1 hay nghiệm thu tại hiện trường. Cần đối chiếu nguồn, inventory và visual review thật. DAT logo thuộc DAT; chỉ đưa lên repository có quyền phân phối phù hợp.
