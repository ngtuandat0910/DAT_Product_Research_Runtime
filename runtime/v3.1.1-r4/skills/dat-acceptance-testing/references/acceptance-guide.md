# DAT Acceptance V3.1 — vận hành
Python 3.10+ và dependencies V2.5/V2.6.1. Chạy trong package đầy đủ tin cậy hoặc runtime kit private đã cung cấp. Windows: mở `RUN_ACCEPTANCE.cmd` tại root kit; Linux/macOS hoặc Codex:
```
python skills/dat-acceptance-testing/scripts/dat_acceptance.py --package . --out acceptance-run --stress
```
Mỗi lần dùng thư mục output mới; không ghi đè. Exit 0 = toàn bộ production gate PASS (chưa khả dụng do cần nghiệm thu ngoài runner), 1 = FAIL, 2 = BLOCKED. Đọc `acceptance.md` và `acceptance.json`, không coi exit 2 là lỗi thuật toán. Software gate và production gate riêng. Runtime kit V3.1.1 chứa đủ tám nhóm test gồm Legacy đã cập nhật và logo DAT người dùng cấp; logo cũ/DOCX tham chiếu vẫn được giữ trong plugin, không cần cho kit. Runner cần source test thật; không lấy kết quả lịch sử làm PASS.

## Real benchmark bundle
Mỗi case: `id` TC01..TC06, `mode` compare/screen/match, `request` và `records` là đường dẫn tương đối tới JSON V3.0, `input_sha256` object request/records chứa hash byte thật, `documents` danh sách path/sha256 của PDF được phép dùng, `expected_author`, `expected` danh sách `{pointer, equals}` với ít nhất 3 assertion và ít nhất một assertion về /results/, `review` gồm reviewer khác người soạn, approved true, date, note, expected_sha256. Hash expected = SHA256 của JSON UTF-8 `json.dumps(expected, ensure_ascii=False, sort_keys=True, separators=(',', ':'))`. Không dùng giá trị mẫu làm đáp án thực. Review phải xác nhận đúng model, revision, region, duty, voltage, frame, đơn vị và phạm vi; lưu original PDF và trang. Tên reviewer là attestation, không xác thực danh tính/chữ ký. Runner kiểm tra hash, phạm vi trang và trạng thái REVIEWED nhưng không xác minh ngữ nghĩa tài liệu. Chỉ chấm assertion của case, không chứng nhận toàn dòng. Không tự tạo review. Truyền `--real-bundle /path/to/bundle.json`. Bản mẫu `real-bundle-template.json` chưa có hồ sơ thực.

## Self-correction
FAIL: mở log, xác định assertion, thực hiện patch nhỏ và bổ sung test; không thay expected chỉ để pass. BLOCKED: bổ sung tài nguyên hoặc nghiệm thu bên ngoài; không hạ cổng. `correction-plan.json` chỉ là kế hoạch khắc phục, không tự sửa package. So sánh baseline/candidate trên cùng fixture và môi trường. Host ChatGPT mới và kỹ sư R&D cần đánh giá độc lập; không dùng kết quả local như host trace. Chưa hỗ trợ API tự khởi tạo phiên ChatGPT hay tự deploy bản sửa.

## V3.1.1
Áp dụng quy tắc ưu tiên trong `../../dat-product-research/SKILL.md` (nếu file nằm trong references) hoặc `../dat-product-research/SKILL.md` (nếu là SKILL.md). Bảng kích thước số bắt buộc; `drawings: []` hợp lệ. Dùng kit hoàn chỉnh V3.1.1 và `diagnose` trước khi chạy; lưu lỗi cụ thể. Report Runtime 2.6.2 dùng lock mới chỉ cho backend đã sửa. S05 thiếu prerequisite hoặc timeout là BLOCKED, lỗi assertion sau preflight là FAIL.
