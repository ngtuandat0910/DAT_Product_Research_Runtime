# DAT Report Runtime V2.6.0

## Phạm vi
Wrapper local không network, dùng nguyên byte 7 file text của Report Engine V2.2 được đọc lại từ release 2.5.0. Logo khóa SHA-256 từ registry DAT hiện hữu; phải có binary thật. Không thay logo bằng test fixture. `RD-CMP-001.docx` là reference, không phải renderer; cảnh báo nếu thiếu. Không tự cài Python, dependency, font hoặc tạo dịch vụ cloud.

## Sử dụng khi package đã mount hoặc đã giải nén runtime kit
Python 3.10+. Cài dependency trong môi trường Python được phép nếu thiếu (không tự tải khi không có quyền):

```bash
python -m pip install -r skills/dat-product-research/scripts/requirements.txt
python skills/dat-report-runtime/scripts/dat_runtime.py preflight --package . --logo /path/to/original-DAT-logo.png
python skills/dat-report-runtime/scripts/dat_runtime.py prepare --package . --logo /path/to/original-DAT-logo.png --data /path/to/report.json --out /path/to/new-run --excel
python skills/dat-report-runtime/scripts/dat_runtime.py attest --out /path/to/new-run --reviewer "Actual reviewer" --note "Actual visual findings" --confirm-visual
```

Trên Windows dùng `py -3` thay `python` nếu cần; đường dẫn có khoảng trắng đặt trong ngoặc kép. Nếu toàn package đã có logo nguyên bản, bỏ `--logo`. `--package` chấp nhận thư mục, ZIP/TAR.GZ một package, hoặc recovery ZIP V2.6 có 7 resource text; dùng `--logo` khi recovery ZIP chưa có logo. Khi đã nằm trong plugin mount đầy đủ có thể bỏ `--package`. Không dùng update-only ZIP; không chạy code chưa kiểm tra nguồn. Đường dẫn `--out` phải là thư mục mới, cha đã tồn tại. Input `drawings[].path` là đường dẫn tương đối từ thư mục chứa JSON; không dùng đường dẫn ngoài thư mục. Chỉ chuẩn bị file sau khi có JSON thật, đúng schema. Chạy offline với tài liệu khách hàng cục bộ. Không cần GitHub Actions hay MCP để render.

## Output
- `DAT_report_REVIEW.pdf`: PDF đã qua kiểm tra tự động, chờ xem trực quan; trạng thái kỹ thuật DRAFT hoặc COMPLETE nằm trong JSON/PDF, không phải nghiệm thu site.
- `DAT_data.xlsx`: tùy chọn.
- `engine-log.json`: preflight, validate, report, check_pdf và Excel.
- `run-manifest.json`: SHA-256 đầu vào/snapshot, file output, tài nguyên, số trang, danh sách preview. Log có thể chứa nội dung kỹ thuật/path cục bộ; giữ riêng tư.
- `previews/page-*.png`: trang đầu/giữa/cuối và trang hình ảnh (tối đa 24 ảnh). Luôn xem toàn bộ PDF nếu phát hành, nhất là trang không có preview.
- `visual-review.json`: receipt khi người kiểm tra thực sự xác nhận, có hash PDF và manifest. Không phải chữ ký số, không tự xác minh ngữ nghĩa tài liệu, không phê duyệt site. Tên PDF vẫn chứa REVIEW; nếu giao sau attest, báo đúng data_state và receipt.

Nếu lỗi, command exit 1 và in JSON BLOCKED. Không tạo/thay thế output cũ. Khi thất bại không trả file từ run trước. Với lỗi font/deps, cài từ môi trường tin cậy, chạy lại preflight; V2.2 tự dò font Unicode tiếng Việt trên Linux/Windows/macOS. Không cung cấp file font. Với lỗi logo, cần đúng PNG gốc 29,651 bytes, SHA-256 theo runtime-lock; nếu registry không khớp bản gốc phải audit, không hạ guard. Không auto approve hoặc biến test thành dữ liệu thật.

## ChatGPT / Codex
Nếu host chưa mount package, đưa recovery ZIP và original PNG vào phiên làm việc/Project có công cụ đọc file, giải nén recovery ZIP trong runtime được phép hoặc nạp nó qua `--package`; kiểm tra file thực sự truy cập được. Không cam kết Project file được mount tự động mọi phiên. Khi host chỉ có text skill, dùng hướng dẫn khôi phục source có checksum; nếu không có executor hoặc thiếu binary thì fallback DRAFT. Không tự xuất file PDF branded nếu không có logo đúng hash. Không lấy asset từ URL public khi 404. Không công khai dữ liệu khách hàng, bản vẽ, logo, log, DB.

## Kiểm thử
`python skills/dat-report-runtime/tests/test_runtime.py` chạy 19 ca, cần source 7 file thật và Python dependencies. Bộ test dùng logo và dữ liệu **SYNTHETIC TEST ONLY**, ghi đè lock trong tiến trình test tạm thời, không thay logo production. Test actual canonical engine PDF/Excel, log, hash, snapshot, fail-closed, archive safety và review receipt. Không coi test logo giả lập là kiểm chứng logo thật. Chưa có test end-to-end ChatGPT/Codex Windows hoặc dữ liệu INVT thật.

## V2.6.1 — logo DAT người dùng cung cấp 29/11/2026
Logo PNG mới 800 × 310 px, 6.557 bytes, SHA-256 `0837f3d51e6d695337558b608ef53ff1193f723aa4a02959e70b62bb0dba4fa5` được khóa riêng trong runtime-lock. Giữ nguyên logo 768 × 291 cũ trong package account; runner ưu tiên file `assets/dat-logo-user-20261129.png` nếu có, hoặc logo cũ đúng hash, hoặc `--logo` trùng một trong hai hash. Không chấp nhận logo bất kỳ khác. Recovery kit mới đã chứa logo người dùng cung cấp; bỏ `--logo` khi chạy. Không public tài sản DAT. Quy tắc này thay thế mọi mô tả trước đó rằng recovery kit không chứa logo hoặc chỉ có một hash.

## V3.1.1
Áp dụng quy tắc ưu tiên trong `../../dat-product-research/SKILL.md` (nếu file nằm trong references) hoặc `../dat-product-research/SKILL.md` (nếu là SKILL.md). Bảng kích thước số bắt buộc; `drawings: []` hợp lệ. Dùng kit hoàn chỉnh V3.1.1 và `diagnose` trước khi chạy; lưu lỗi cụ thể. Report Runtime 2.6.2 dùng lock mới chỉ cho backend đã sửa. S05 thiếu prerequisite hoặc timeout là BLOCKED, lỗi assertion sau preflight là FAIL.
