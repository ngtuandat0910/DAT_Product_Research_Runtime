# Runtime V2.5
Python 3.10+, PyMuPDF >=1.23 (find_tables tùy version), SQLite stdlib. Chạy trong thư mục riêng được phép; không đưa PDF, text extraction, evidence hoặc .sqlite lên repo Public. Không cần mạng cho runtime. Giới hạn 100 MiB/file, 2000 trang; chia batch cho manual lớn. Không dùng OCR tự động.

```bash
python scripts/dat_pdf_sku.py init sku.sqlite
python scripts/dat_pdf_sku.py extract manual.pdf --start 1 --end 30 --out extraction.json
python scripts/dat_pdf_sku.py ingest sku.sqlite manual.pdf candidate-batch.json
python scripts/dat_pdf_sku.py lookup sku.sqlite --manufacturer INVT --series GD200A --sku EXACT-SKU --out lookup.json
python -m unittest discover -s tests -v
```

`EXACT-SKU` chỉ là placeholder, không phải mã đặt hàng. Điền batch từ PDF thực theo mẫu; SHA lấy từ extraction.json. Cần đối chiếu trang PDF với trang in; kiểm tra header/đơn vị và nguồn chính hãng. PDF phải có SKU và giá trị trong cùng đoạn evidence, mọi fact ban đầu CANDIDATE. Không tự đổi CANDIDATE sang REVIEWED. Sau khi kỹ sư duyệt trực quan, dùng `review sku.sqlite FACT_ID manual.pdf --reviewer REVIEWER --note 'Ghi rõ trang, bảng và điều kiện đã kiểm tra' --visual-confirmed`. Không chạy review thay người dùng. Mâu thuẫn không được tự giải quyết; bổ sung nguồn đúng phạm vi và xử lý có kiểm soát. Lookup trả tất cả bản ghi cùng khóa; không bao phủ SKU toàn Series. Không tự export hoặc push catalog public. Báo cáo DAT giữ engine V2.2 và kiểm tra độc lập.

File runtime ZIP độc lập chỉ chứa module V2.5, không có logo DAT hoặc Report Engine. Không khẳng định sửa lỗi preflight V2.2. Test hiện tại là synthetic, chưa xác minh PDF hãng, scan, bảng phức tạp, Windows hoặc host ChatGPT.
