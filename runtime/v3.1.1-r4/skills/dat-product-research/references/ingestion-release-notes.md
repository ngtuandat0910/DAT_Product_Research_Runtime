# 2.4.0 — INVT Knowledge Ingestion
- Source index INVT trên GitHub: 48 khóa tìm kiếm từ 5 nhóm đã đọc, 6 mục tài liệu; phạm vi PARTIAL, không đủ toàn bộ Series/SKU. 7 trang discovery bổ sung.
- Catalog GitHub 1.1.0: 3 CANDIDATE GD200A cấp Series từ trang sản phẩm; 0 REVIEWED SKU. Không mirror manual.
- Skill dat-invt-ingestion và crawler HTML có giới hạn tốc độ, robots, host allowlist, no redirects, chỉ metadata discovery, không ghi GitHub. 17/17 test offline; network Python DNS lỗi, chưa chạy crawl live. Web đã đọc nguồn công khai; screenshot PDF catalogue thất bại, không xác nhận bản vẽ.
- V2.2/V2.3 guard giữ nguyên; logo và DOCX package giữ nguyên. Không truy cập được archive binary để chạy full regression; không chứng nhận ChatGPT/Codex runtime, logo thực, PDF end-to-end. Bản cập nhật private, không phải production certification.

## V2.4.1
Sửa phân trang .html, thêm nhóm danh mục, xác nhận quyền trước crawl, kiểm tra robots có User-agent và dừng khi truy cập bị hạn chế. Mã nguồn và workflow read-only đã được tạo trên GitHub; chưa chứng minh crawl online hoặc nhập SKU. Không có lịch chạy tự động online. Giữ nguyên tài nguyên và các cổng V2.2/V2.3.
