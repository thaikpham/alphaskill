# Thử với 10–20 người trước khi mở rộng

Hai phần: phần đầu gửi cho người thử, phần sau dành cho người tổ chức.

## Phần 1. Gửi cho người thử

Cảm ơn bạn đã giúp. Mất khoảng 45 phút, chia ra mấy ngày cũng được. Mục đích là tìm chỗ khó hiểu và chỗ sai, nên cứ chê thẳng.

1. Cài theo [bat-dau.md](bat-dau.md). Ghi lại **mấy phút thì xong** và **kẹt ở bước nào**.
2. Làm ít nhất hai việc hợp với bạn:
   - **Dịch:** 10 mục menu hoặc một đoạn hướng dẫn máy Sony. Sửa chỗ bạn không ưng, bằng lời bình thường.
   - **Viết:** một bài ngắn về máy hoặc ống kính bạn đang dùng, rồi nhờ chấm.
   - **Hỏi:** 5 câu học viên hay hỏi bạn, hoặc 5 câu bạn từng thắc mắc.
3. **Hôm sau mở phiên mới**, làm lại một việc gần giống. Xem AI có nhớ chỗ bạn đã sửa không.
4. Điền [phiếu phản hồi](https://github.com/thaikpham/alphaskill/issues/new?template=phan-hoi.yml), khoảng 5 phút.

Phiếu là công khai trên GitHub: **đừng dán** nội dung mật, tên khách, ảnh có người khác. Không có tài khoản GitHub thì chép câu hỏi trong phiếu, trả lời qua tin nhắn cho người mời bạn. Plugin không tự gửi gì cho ai: [PRIVACY.md](../PRIVACY.md).

## Phần 2. Cho người tổ chức

### Mời ai
Trộn đủ nhóm, vì mỗi nhóm hỏng ở một chỗ khác nhau:

| Nhóm | Số người | Để biết |
|---|---|---|
| Người viết nội dung, chủ blog máy ảnh | 4–6 | Bài có dùng được không, chấm điểm có công bằng không |
| Người dạy nhiếp ảnh | 3–4 | Câu trả lời có đúng không, kho thiếu gì |
| Người dùng máy Sony, ít rành máy tính | 3–5 | Có tự cài được không |
| Người dịch, biên tập | 2–3 | Thuật ngữ, câu chữ |

Có ít nhất 4 máy Windows, 3 máy Mac; đủ cả Claude, ChatGPT/Codex và Gemini; ít nhất 3 người chỉ dùng ứng dụng chat. Mời 3 người trước, sửa những gì họ vấp, rồi mới mời tiếp.

### Đo gì và khi nào được mở rộng

| Câu hỏi | Lấy số ở đâu | Mức để mở rộng |
|---|---|---|
| Tự cài được không cần hỏi | Phiếu, câu 3 | Ít nhất 8/10 người |
| Thời gian từ lúc đọc hướng dẫn đến kết quả đầu tiên | Phiếu, câu 4 | Phân nửa số người dưới 15 phút |
| Lần sau còn nhớ chỗ đã sửa | Phiếu, câu 7 | Ít nhất 8/10 người có thử |
| Sai nghĩa hoặc thông tin bịa mà AI nói chắc | Phiếu, câu 6 | Không còn lỗi nào chưa sửa |
| Sẽ dùng tiếp | Phiếu, câu 8 | Ít nhất 6/10 người |
| API công khai | Workflow **API** | Không quá 1 lần đỏ trong 2 tuần |

Đây là mức đề xuất để bắt đầu. Với 10–20 người, con số chỉ cho thấy hướng; lý do họ viết ra quan trọng hơn.

### Lịch gợi ý
- **Tuần 1:** 3 người đầu. Ngồi xem một người cài mà không nhắc, ghi lại chỗ họ dừng.
- **Tuần 2:** sửa, phát hành bản mới, mời đủ nhóm.
- **Tuần 3:** gom phiếu, xếp lỗi theo số người gặp, sửa những lỗi từ 2 người trở lên.
- **Tuần 4:** hỏi lại từng người có còn dùng không. Quyết định mở rộng, thử thêm, hoặc dừng.

### Trước khi mời người đầu tiên
- [ ] Biết chắc phần dữ liệu công khai (bảng thuật ngữ, quy tắc) được phép công khai.
- [ ] Đã gộp và phát hành bản muốn thử; workflow **CI**, **Release**, **API** đều xanh.
- [ ] Đã bật **Settings → Security → Private vulnerability reporting** để người ta có chỗ báo lỗ hổng.
- [ ] Đã tự cài lại từ đầu trên một máy sạch theo đúng `bat-dau.md`.
