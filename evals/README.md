# Bộ kiểm tra công khai

Vài bài viết tay cho `claude plugin eval`, chỉ dùng dữ liệu công khai (`data-sample/`). Chạy ở thư mục gốc của repo; lệnh gọi Claude thật và tính vào hạn mức của bạn:

```bash
uv run alphaskill eval --public --runs 1
```

Lệnh này chép skill và dữ liệu mẫu ra thư mục tạm rồi mới gọi `claude plugin eval`, vì công cụ đó từ chối repo có `.venv` (uv dùng liên kết cứng).

Với GPT hoặc Gemini, thêm `--ai gpt` hoặc `--ai gemini` (cần Codex CLI hoặc Gemini CLI đã đăng nhập; Gemini CLI chỉ nhận gói doanh nghiệp hoặc API key trả phí, Antigravity CLI chưa chấm được). Tiêu chí loại `tool_used` được bỏ qua ở đó vì dùng tên công cụ của Claude Code; thay vào đó xem `skill_used`.

Đừng thêm bài có chuỗi menu nội bộ của Sony hay bài viết của người dùng vào đây. Những lần sửa riêng tư đã có `uv run alphaskill eval`: lệnh đó tự sinh bài kiểm tra trong thư mục tạm.
