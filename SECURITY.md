# Bảo mật

## Báo lỗ hổng
Đừng mô tả lỗ hổng trong issue công khai. Vào thẻ **Security** của repo → **Report a vulnerability**: https://github.com/thaikpham/alphaskill/security/advisories/new. Nếu nút đó chưa bật, mở một issue chỉ ghi "cần báo lỗi bảo mật", không kèm chi tiết, và người giữ repo sẽ mở kênh riêng.

Nên có: phiên bản (`data_info` hoặc `alphaskill --version`), hệ điều hành, các bước tái hiện, hậu quả. Đây là dự án của một người làm ngoài giờ: thường có phản hồi đầu tiên trong vòng một tuần, không có thưởng tiền.

## Phiên bản được sửa
Chỉ bản phát hành mới nhất.

## Phạm vi
- **Có:** đọc hoặc ghi file ngoài thư mục được phép; chạy lệnh từ nội dung bài viết, note hay chuỗi menu; làm lộ dữ liệu riêng qua API công khai, `alphaskill serve --login` hoặc `alphaskill share`; làm API công khai ngừng chạy bằng vài yêu cầu.
- **Không:** thử tải nặng vào `api.alphacolorlab.com` (xin đừng làm); lỗi của Claude, ChatGPT, Gemini hay Cloudflare; nội dung AI viết sai (mở issue bình thường).

## Cách plugin hạn chế rủi ro
- API công khai chỉ đọc, chỉ có dữ liệu mẫu, không có đường ra Internet, giới hạn kích thước và số yêu cầu.
- Máy chủ riêng bỏ mọi công cụ nhận đường dẫn file hoặc địa chỉ web từ người gọi.
- Công cụ ghi file luôn ghi ra file mới; file gốc của Sony không bị ghi đè.
- Skill không can thiệp firmware.

---

**English.** Please report vulnerabilities privately through the Security tab ("Report a vulnerability"), not in a public issue. Only the latest release gets fixes. Do not load-test the public API.
