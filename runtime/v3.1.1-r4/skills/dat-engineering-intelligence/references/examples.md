# Ví dụ thực thi V3.0
Từ root package/runtime kit, Python 3.10+. Dùng thư mục làm việc riêng, không thay đổi file nguồn. Cài dependencies của V2.5/V2.6.1 trong venv khi cần trích PDF và xuất report; core V3.0 chỉ cần stdlib.

```bash
python skills/dat-pdf-sku/scripts/dat_pdf_sku.py lookup sku.sqlite --manufacturer INVT --series GD200A --sku EXACT-SKU --out lookup.json
python skills/dat-engineering-intelligence/scripts/dat_intelligence.py normalize normalize-request.json --out normalized.json
python skills/dat-engineering-intelligence/scripts/dat_intelligence.py screen screen-request.json --records lookup.json --out screen-result.json
python skills/dat-engineering-intelligence/scripts/dat_intelligence.py match match-request.json --records merged-lookup.json --out match-result.json
python skills/dat-engineering-intelligence/scripts/dat_intelligence.py compare compare-request.json --records merged-lookup.json --out compare-result.json
python skills/dat-product-research/scripts/dat_engine_v22.py validate report.json
python skills/dat-report-runtime/scripts/dat_runtime.py preflight --package .
python skills/dat-report-runtime/scripts/dat_runtime.py prepare --package . --data report.json --out new-report-run --excel
```
`EXACT-SKU` là placeholder. Gộp `records` từ exact lookup của từng đối tượng thật, không sửa provenance. Các request mẫu trong `references/examples/` sử dụng mã TEST, không phải mã hãng. Dùng để kiểm thử logic, không được dùng cho báo cáo kỹ thuật thật. Không chạy attest trước khi xem toàn bộ PDF. Không nạp dữ liệu synthetic vào database production.

Báo cáo: chuyển kết quả có căn cứ vào trường đã định nghĩa của report-schema V2.2. Ghi rõ phương pháp sàng lọc và điều kiện. Giữ các điều kiện kỹ thuật không tính được là chưa xác minh. Không suy ra DIRECT từ SCREEN_PASS. Không thay đổi hash của runtime V2.6.1.

Test core và pipeline: `python -m unittest discover -s skills/dat-engineering-intelligence/tests -v`. Pipeline cần V2.5 và PyMuPDF. Khi thiếu runtime/records, báo NOT_RUN và không tự tạo số liệu thay thế.

## HTML Review từ cùng dữ liệu báo cáo
Sau khi `dat_runtime.py prepare` thành công, có thể gọi `python skills/dat-engineering-intelligence/scripts/dat_report_html.py --package . --data report.json --run new-report-run --out DAT_report_REVIEW.html`. Renderer kiểm tra hash PDF, log, preview, resource và snapshot JSON/drawings khớp lần prepare; gọi lại validator V2.2, render đủ 20 mục, bảng, nguồn, hình gốc và logo. HTML offline, escape nội dung, không script hoặc remote assets; chỉ là bản review chưa phê duyệt, không phải PDF nghiệm thu hay bằng chứng kiểm tra trực quan. Giữ file report.json gốc và output JSON V3.0 cạnh hồ sơ, không ghi đè. Nếu HTML lỗi, báo rõ, không thay đổi file PDF.
