# DAT Product Research Runtime

Kho phân phối riêng cho Runtime V3.1.1 R4 (không phải plugin installer).

- [GitHub Releases](https://github.com/ngtuandat0910/DAT_Product_Research_Runtime/releases)
- [Mã nguồn Runtime](runtime/v3.1.1-r4/)
- [Hướng dẫn sử dụng](runtime/v3.1.1-r4/README.md)
- [Kiểm tra đóng gói](https://github.com/ngtuandat0910/DAT_Product_Research_Runtime/actions)

## Bản R4
Tên file: `DAT_Product_Research_Runtime_V3.1.1_R4.zip` (139270 bytes, 77 tệp).
SHA-256 gốc đã khóa: `4974ef239c8e09248211e9edd68c715554ea4cd5b17913aebc83449c4aebeccd`.
CI chỉ phát hành ZIP nếu manifest và ZIP khớp từng byte với bản gốc. Không dùng file phát hành nếu chưa xác minh hash.

## Test trên ChatGPT
Tải ZIP từ Release vào Python bằng công cụ được host hỗ trợ, kiểm tra SHA-256 và chạy `python DAT_Product_Research_Runtime_V3.1.1_R4.zip --out dat-preflight-new`. Báo đường dẫn thật, hash, exit code và log mới. Không tái tạo mã nguồn nếu không truy xuất được ZIP; báo BLOCKED rõ nguyên nhân.

Không yêu cầu Remote MCP, Render hay API Key. Việc có file trên GitHub không chứng minh ChatGPT có thể chuyển file vào executor. Repo public, logo DAT thuộc DAT; không có hồ sơ khách hàng, token hay dữ liệu SKU reviewed.
