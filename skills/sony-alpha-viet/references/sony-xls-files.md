# File dịch của Sony (`*_TranslationCheck_VN.xls`)

Chỉ cần cho người làm việc với bộ file này. Công cụ `xls_*` ẩn theo mặc định; bật bằng `"tools": "xls"` (hoặc `"all"`) trong `~/.config/sony-alpha-viet/config.json` rồi mở lại phiên. Quy tắc dịch chung: `sony-menu-terms.md`.

- **Rà toàn bộ một bộ file đã dịch:** `mcp__sony-alpha-viet__xls_review(folder, out_csv)` chấm mọi dòng của mọi file trong thư mục. Bản được chấm là **AN nếu có, không thì cột VI**. Cột VI là bản cũ của Sony, quét riêng cột VI hoặc nhầm sang thư mục nguồn sẽ ra hàng nghìn lỗi giả (đã gặp). Chỉ ghi AN cho **lỗi thật**: sai nghĩa, sai thuật ngữ khóa, chính tả hay mã hóa, lệch bộ nhớ đã duyệt. Dòng BORDER/OVER/CHECK đưa vào file rà soát độ rộng (CSV, note Obsidian) kèm gợi ý; không ghi AN khi chưa xác nhận bằng SonyTool, trừ khi người dùng bảo áp luôn: khi đó AV mở đầu bằng "Width to be confirmed with SonyTool (estimated overflow)." Ghi kết quả ra thư mục mới.
  - `variant_word_choice`: cùng chuỗi gốc (bỏ qua icon/biến) mà dịch khác, và bản đa số vẫn vừa khung của dòng lệch. Đây mới là lệch thật. Bản ngắn ở khung hẹp là rút gọn hợp lệ, không báo.
  - `locked_term` là lỗi (`ok=False`): cả nhãn là một thuật ngữ khóa mà bản dịch dùng chữ khác. Ngoại lệ do ngữ cảnh (Active = Chủ động là của SteadyShot; giá trị bật công cụ nhà phát triển là "Hoạt động") phải do người dùng duyệt cho đúng chuỗi đó: `remember_translation(…, approved=True)`. `xls_review` chấm lại cả bản đã duyệt nên vẫn liệt kê ngoại lệ này; đọc cột Reference trước khi sửa.
  - Trước khi viết AV kiểu "Glossary X = Y", tra lại glossary (`lookup_term`). Đã gặp AV trích sai glossary để biện minh cho bản dịch trái thuật ngữ khóa.
- Đọc: `mcp__sony-alpha-viet__xls_read(path, only_flagged=True)` lấy dòng vi phạm; layout lấy từ file.
- **Không mở rồi lưu file Sony bằng LibreOffice/Excel**: lưu đè có thể cắt các dòng phụ của Sony (đã gặp: 7.094 → 2.002 dòng) và đổi `\r\n` trong tiêu đề. Nếu số dòng sheet VN giảm bất thường so với bản gốc, báo người dùng trước khi dùng file.
- Ghi: `mcp__sony-alpha-viet__xls_write(src, out, proposals)` — chỉ ghi AN (đề xuất), AU (loại lỗi), AV (lý do bằng **tiếng Anh**, Sony Nhật đọc). Luôn ghi ra file mới. Chỉ đề xuất khi thực sự khác bản hiện tại.
- **Rà lần 2 (dòng đã có AN):** `xls_write(..., overwrite=True)`; mặc định engine từ chối ghi vào ô đã có giá trị. Giữ AU cũ, nối lý do mới vào AV: `<AV cũ> | Review 2: …`. Trình tự: sao lưu thư mục output → ghi ra thư mục mới → so mọi ô khác của sheet VN phải giữ nguyên → mới chép đè vào output → `remember_translation(en, vi, tm_id=S#, approved=True)` cho từng chuỗi người dùng đã duyệt để bộ nhớ khớp file.
- **Áp bảng thuật ngữ đã chốt vào cả bộ file** (bảng cross-check gồm English, Vietnamese = bản đang dùng, AGREED): `mcp__sony-alpha-viet__xls_apply_agreed(folder, agreed_csv, out_folder, apply_overflow=False, width_csv)`.
  - Mỗi dòng ghép với AGREED theo English. Nếu một chuỗi English có nhiều dòng AGREED, chọn dòng có cột Vietnamese trùng bản hiện tại (AN nếu có, không thì VI).
  - Không đụng dòng giữ tiếng Anh, dòng không có trong bảng, dòng mà AN đã bằng AGREED.
  - AGREED trùng VI mà đang có AN: xóa AN/AU/AV.
  - Đề xuất mới: AN = AGREED; AU "Suggest a better translation" ("By a spelling error" nếu chỉ khác dấu hoặc hoa thường); AV là lý do cụ thể dạng `'cũ' → 'mới'`, câu viết lại nhiều thì ghi lý do chung.
  - Đã có AN khác AGREED: AN = AGREED, giữ AU, AV = `<AV cũ> | Review 2: <lý do>`.
  - Dòng AGREED ước lượng tràn khung: engine **thử xuống dòng lại trước** (`core.rebreak`, cùng chữ, ngắt dòng mới). Vừa thì ghi bản đó, AV có "Line breaks re-arranged to fit the frame". Không vừa thì mặc định bỏ qua và liệt kê trong `width_csv` để kiểm bằng SonyTool. Người dùng bảo áp luôn thì dùng `apply_overflow=True`; AV có thêm ghi chú SonyTool ở trên.
  - Bản sao Google Sheets của bộ file: làm cùng quy tắc. Ghi qua tab phụ (dữ liệu khóa theo số dòng + công thức), đọc lại so với kế hoạch, rồi mới dán giá trị vào AN/AU/AV và xóa tab phụ. Không gõ tay hàng nghìn ô.
  - File gộp `*_EN_JP_VN`: chỉ sửa cột Vietnamese, đặt bằng bản cuối của từng S# trong bộ file (AN nếu có, không thì VI) để hai nơi khớp nhau.
- **Rút gọn danh sách cần kiểm SonyTool** (dòng AV có "Width to be confirmed with SonyTool"). Làm theo lượt 26/11/2026 trên 247 dòng ILDC:
  - Xuất danh sách: File, Dòng, S#, English, AD, AN, Max Width, Font W/H, Rows, Line Feed, % ước tính, lý do; thêm cột "Kết quả SonyTool" (Vừa khung/Tràn) và "Đề xuất rút gọn".
  - **Xuống dòng lại trước khi rút chữ** (`core.rebreak`, cũng là gợi ý đầu tiên của `suggest_short`). Line Feed Off: số dòng cho phép = max(Rows, số dòng EN); giữ ngắt câu sẵn có nếu được, dòng "Khe 1/2" (Slot) đứng riêng ở cuối, tránh dòng chỉ một chữ. Line Feed On: bỏ ngắt dòng thủ công, máy tự xuống dòng. Lượt 26/11: 89/247 dòng chỉ cần xuống dòng lại.
  - Còn tràn thì rút chữ theo quy tắc 3, không viết tắt rụng chữ. Đo lại từng phương án bằng `check_fit`; ghi % ước tính và lý do cho từng đề xuất.
  - Dòng mà bản hiện tại (cả AD) cũng ước tính tràn nhiều lần: nghi Max Width sai, không đề xuất, ghi "cần xem khung thật trong SonyTool".
  - **Thuật ngữ khóa không rút dù tràn** (duyệt 26/11): "Vòng xoay của tôi 1→2→3", "Công cụ nhà phát triển" giữ nguyên, không đổi sang tiếng Anh; để SonyTool quyết định. Khung hẹp được phép: chế độ S = "Ưu tiên tốc độ" (khi "Ưu tiên màn trập" không vừa), "Tăng tốc khi giữ", "Nối USB-LAN/chia sẻ", "Điều khiển PC".
  - Áp đề xuất: AN = bản rút gọn, giữ AU; trong AV bỏ câu "Width to be confirmed with SonyTool (estimated overflow).", nối `| Review 3: Shortened to fit the frame. 'cũ' → 'mới'.` hoặc `| Review 3: Line breaks re-arranged to fit the frame; wording unchanged.`; dòng còn sát khung (93–100%) thêm "Borderline width (est. NN% of Max Width): please confirm with SonyTool."
  - Cập nhật cùng lúc: 8 file (AN/AU/AV), bảng thuật ngữ (cột AGREED, trừ dòng mà khung rộng ở file khác vẫn dùng bản đầy đủ), file gộp `*_EN_JP_VN` (theo S#), bộ nhớ dịch (`prev_vi` giữ bản Sony gốc, `note` chỉ còn cho dòng sát khung hoặc chưa rút).
- Có file gộp `*_EN_JP_VN.xls` (Sheet1: S#, JP, EN, VI) thì sửa cột VI cùng lúc: `xls.biff.apply_cells(stream, {(row0, 3): vi}, overwrite=True, sheet="Sheet1")`.
- AU hợp lệ: Suggest a better translation · By a fatal error as photographic terms · By a spelling error · By a grammatical error · By the other reason.

## Kiểm tra trước khi gửi Sony (bắt buộc)
1. **Kiểm tra chéo 4 persona** theo `persona-review.md`: chuyên viên sản phẩm Sony Việt Nam, biên tập viên ảnh, người dùng Alpha lâu năm, photographer đa hãng. Chưa qua bước này thì không giao bản cuối.
2. **Kiểm tra bằng người Việt:** xuất file rà soát 2 cột English | Vietnamese đã lọc trùng (`alphaskill review-pairs <thư_mục> <out.xlsx> <mapping.json>`). Nhóm sửa xong thì áp lại vào mọi dòng của cả bộ file, kiểm bằng engine, viết AV mới, cập nhật bộ nhớ khi người dùng duyệt, rồi mới chốt.
