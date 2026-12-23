# Quyền riêng tư

Cập nhật 23/12/2026. Áp dụng cho plugin/extension `sony-alpha-viet`, lệnh `alphaskill` và API công khai `api.alphacolorlab.com`.
English summary at the end.

## Tóm tắt
- Plugin không gửi dữ liệu về cho tác giả. Không có theo dõi, không có thống kê sử dụng.
- Những gì plugin học nằm trên máy bạn. Bạn mở ra đọc, sửa hoặc xóa lúc nào cũng được.
- Bạn gửi gì cho API công khai thì API xử lý xong rồi bỏ, không lưu.

## Khi cài trên máy (Claude Code, Codex, Antigravity, Gemini CLI)

**Lưu trên máy bạn**, mặc định ở `~/.local/share/sony-alpha-viet/data`:
- bản dịch, thuật ngữ bạn duyệt; bài học từ những lần bạn sửa (câu trước, câu sau, lý do);
- câu hỏi mà kho kiến thức chưa trả lời được, tiêu chí blog hay trượt.

**Đọc trên máy bạn:** cuối mỗi lượt, một đoạn mã nhỏ (`hooks/stop.py`) đọc nhật ký của phiên đang mở để xem bạn có vừa sửa nội dung không, rồi nhắc AI ghi lại. Nó không gửi gì đi. Tắt: `SONY_VN_REMIND=0`.

**Gửi ra ngoài, chỉ trong các trường hợp này:**
- Công ty cung cấp AI bạn đang dùng (Anthropic, OpenAI, Google...) nhận nội dung cuộc trò chuyện, gồm cả kết quả công cụ, theo chính sách của họ.
- Bạn nối thư mục dữ liệu với kho git riêng: dữ liệu được đẩy lên đúng kho đó. Tắt: `SONY_VN_SYNC=0`.
- Bạn nhờ kiểm nguồn trong bài (`citation_checker`) hoặc nạp Help Guide (`ingest_helpguide`): máy bạn mở các địa chỉ web đó.
- Lúc cài và cập nhật: `uv` tải thư viện Python từ PyPI, và tải Python nếu máy chưa có.

`alphaskill share` chỉ ghi bài học ra một file để bạn tự đọc và tự gửi.

**Xóa:** xóa thư mục dữ liệu ở trên và `~/.config/sony-alpha-viet`, rồi gỡ plugin. Có kho git riêng thì tự xóa kho đó.

## API công khai và máy chủ MCP ở `api.alphacolorlab.com`
- Chỉ đọc, không cần tài khoản. Chữ bạn gửi được xử lý trong bộ nhớ rồi bỏ. Máy chủ không ghi vào đĩa, không ghi nhật ký từng yêu cầu và không có đường ra Internet.
- Địa chỉ IP được dùng để đếm số yêu cầu trong một phút, nhằm chống lạm dụng.
- API chạy trên Cloudflare. Cloudflare xử lý kết nối và có thể giữ số liệu kỹ thuật theo [chính sách của họ](https://www.cloudflare.com/privacypolicy/).
- Khi có lỗi, thông báo lỗi của máy chủ được giữ trong thời gian ngắn để sửa.
- **Đừng gửi nội dung mật**, ví dụ menu của máy chưa ra mắt. Cần dịch loại đó thì dùng bản cài trên máy.

## Máy chủ riêng (`alphaskill serve --login`)
Chạy trên máy của bạn, chỉ mở bằng khóa của bạn. Ứng dụng web bạn nối vào sẽ nhận kết quả mà nó hỏi.

## Hỏi và báo lỗi
Mở một issue tại https://github.com/thaikpham/alphaskill/issues (không dán nội dung riêng tư). Lỗ hổng bảo mật: xem [SECURITY.md](SECURITY.md). Thay đổi của trang này được ghi trong lịch sử git.

---

**English summary.** The plugin sends nothing to its author: no tracking, no usage statistics. What it learns stays in a folder on your computer, and in your own private git repo if you connect one. Your AI provider receives the conversation, tool results included, under its own policy. The public API handles text in memory, stores none of it, keeps no per-request log, and counts requests per IP address for rate limiting; it runs on Cloudflare. Do not send confidential strings to the public API.
