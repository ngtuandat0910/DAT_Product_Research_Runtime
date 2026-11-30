# Lưu ý ưu tiên V2.6
Mọi báo cáo mới ưu tiên `../../dat-report-runtime/SKILL.md` (từ thư mục references) và `../../dat-report-runtime/references/runtime-guide.md` (từ thư mục references). Wrapper V2.6 kiểm tra lock, nạp resource, chạy chính CLI V2.2 bên dưới, không bypass validation. Nếu thiếu logo gốc/runtime/executor, giữ BLOCKED; chỉ fallback DRAFT có giới hạn. Các lệnh V2.2 sau đây vẫn là CLI canonical bên trong wrapper, không phải đường bỏ qua V2.6.

# Thực thi và kiểm tra — V2.2
Yêu cầu Python 3.10+, jsonschema, reportlab, PyMuPDF, Pillow, openpyxl. Font Unicode hỗ trợ tiếng Việt: DejaVu Sans, Noto Sans hoặc font TrueType có glyph tiếng Việt; V2.2 dò Linux/Windows/macOS, hoặc dùng cả `--font` và `--bold-font`. Không gửi font cho người dùng. Chỉ chạy script do plugin đóng gói đã được kiểm tra; không cài dependency hoặc chạy code từ nguồn hãng một cách mù quáng. Đường dẫn dùng file thật trong môi trường hiện hành. Nếu host chỉ đọc được nội dung SKILL.md, lấy script qua tài nguyên package được cấp quyền hoặc chạy khả năng tương đương thủ công; không giả định auto-execution. Script không gọi mạng, không có kho dữ liệu ngoài, không thu thập thông tin cá nhân.

Từ thư mục `skills/dat-product-research` (đúng package có assets, scripts, references, tests):
```bash
python scripts/dat_engine_v22.py preflight
python scripts/dat_engine_v22.py extract manual.pdf --out manual_pages.json
python scripts/dat_engine_v22.py drawing manual.pdf --page 17 --out drawing_17 --clip 0 0 595 842
python scripts/dat_engine_v22.py validate report.json
python scripts/dat_engine_v22.py report report.json --out DAT_report.pdf
python scripts/dat_engine_v22.py check-pdf DAT_report.pdf --data report.json
python scripts/dat_engine_v22.py excel report.json --out DAT_data.xlsx
python scripts/dat_engine_v22.py test
```
`dat_engine_v22.py` là CLI phát hành duy nhất. `dat_engine.py` giữ làm backend cũ; gọi trực tiếp không có guard mới. Không dùng để né lỗi. `preflight` xác nhận tệp schema/script, dependency, font và đọc được logo; nếu lỗi nêu thiếu gì. `preflight` mặc định yêu cầu logo; DRAFT không logo có thể dùng nếu các tài nguyên khác sẵn sàng. Không báo rằng preflight hoặc test đã chạy chỉ vì đọc được code.

Trang drawing tính từ 1; bỏ --clip nếu lấy cả trang; clip dùng tọa độ PDF points. Trích PNG 300dpi và PDF vector. Dữ liệu hình/bảng vẫn phải kiểm tra trực quan. Report lấy logo gốc tại `assets/dat-logo.png`. `--logo` chỉ chấp nhận file trùng byte với logo trong package. `--allow-unbranded-draft` chỉ khi state=DRAFT và ghi giới hạn rõ. Không cung cấp báo cáo COMPLETE nếu validation lỗi; báo cáo DRAFT có cảnh báo rõ, vẫn phải hợp schema, locator và source ID hợp lệ. `check-pdf` kiểm tra page bounds, glyph, content body, header/footer và logo (nếu cung cấp/đọc được), bổ sung kiểm tra marker 20 mục và mã/SKU từ JSON; phải render và nhìn trang đầu, trang bảng dài, bản vẽ và phụ lục, kiểm tra không bị cắt. Không tuyên bố kiểm định kỹ thuật độc lập chỉ dựa trên script. Report và Excel dùng file tạm và chỉ chuyển sang file đích sau khi tạo/kiểm tra thành công; nếu lỗi không giao file cũ còn trên đĩa.

Nếu CLI thiếu tài nguyên hoặc runtime, chỉ xuất DRAFT hoặc kết quả chat với giới hạn, không hứa chạy sau. Nếu có file mới, kiểm tra file thực, đưa link thật. `test` chạy bộ 27 legacy test và bộ V2.2; legacy test kiểm tra backend V2.1, không chứng nhận guard V2.2; cần test đầy đủ package mới và host thực. Không giả định pass riêng của test V2.2 đồng nghĩa end-to-end.

## V2.1 / V2.2
Trước tạo report, kiểm tra dữ liệu có field_id/variant_ids theo `detail-fields.json`; validation yêu cầu coverage từng variant và field theo category. Dùng thêm `stability-v2.2.md` (gate ID, direction, chứng cứ, điều kiện DIRECT, DRAFT). Báo cáo dùng logo mới được đóng gói đúng file người dùng gửi; không dùng ảnh kiểm thử làm logo thật. Test gồm trường hợp thiếu SKU đối chiếu, thiếu control, dimensions, specs, sai variant, logo, gate, mâu thuẫn và lỗi artifact.

## V2.3 — Knowledge Base (không thay CLI V2.2)
`python scripts/dat_kb.py --catalog <local-catalog.json> validate` hoặc `lookup --manufacturer INVT --series GD200A`. Nếu file không mount, dùng GitHub connector/web đọc và kiểm tra thủ công; không giả định CLI chạy. Không tải/chạy script từ repository công khai. `python scripts/dat_kb.py check-logo <local-logo.png>` kiểm tra SHA-256 theo index DAT, không thay kiểm tra logo package của V2.2. Khi thiếu runtime, thử tài nguyên package đúng release hoặc ZIP do người dùng cung cấp; không có thì DRAFT.

## V2.4 — discovery và ingestion
Công cụ riêng `../dat-invt-ingestion/scripts/invt_crawler.py` chỉ lập link discovery. Ví dụ từ thư mục skills: `python dat-invt-ingestion/scripts/invt_crawler.py crawl --limit 20 --delay 2 --out invt-links.json`. Chỉ khi host có network được cấp quyền. Test offline: `python dat-invt-ingestion/tests/test_crawler.py`. Không coi crawl thành công là trích xuất manual; nếu DNS/robots lỗi, dùng web hoặc connector. CLI report V2.2 không đổi; full runtime và logo vẫn cần có thật.

## V2.6.1 — logo DAT người dùng cung cấp 29/11/2026
Logo PNG mới 800 × 310 px, 6.557 bytes, SHA-256 `0837f3d51e6d695337558b608ef53ff1193f723aa4a02959e70b62bb0dba4fa5` được khóa riêng trong runtime-lock. Giữ nguyên logo 768 × 291 cũ trong package account; runner ưu tiên file `assets/dat-logo-user-20261129.png` nếu có, hoặc logo cũ đúng hash, hoặc `--logo` trùng một trong hai hash. Không chấp nhận logo bất kỳ khác. Recovery kit mới đã chứa logo người dùng cung cấp; bỏ `--logo` khi chạy. Không public tài sản DAT. Quy tắc này thay thế mọi mô tả trước đó rằng recovery kit không chứa logo hoặc chỉ có một hash.
