---
name: sony-alpha-viet
description: Dịch và biên tập tiếng Việt cho tài liệu/menu Sony Alpha (nguồn Anh hoặc Nhật); viết và audit blog tiếng Việt tối ưu SEO + AIO (AI Overviews); chuẩn hóa thuật ngữ nhiếp ảnh; làm bộ não thứ hai cho Sony Camera Trainer (kiến thức nhiếp ảnh, giáo án, trả lời học viên). Dùng khi người dùng nói "dịch menu Sony", "dịch hướng dẫn/tài liệu Sony", "viết blog Sony Alpha", "SEO AIO tiếng Việt", "audit bài viết", "dạy nhiếp ảnh", "giáo án", "học viên hỏi", "bài thực hành", hoặc nhắc tới OSD, ILDC, TranslationCheck, thuật ngữ máy ảnh tiếng Việt, A7/A7R/A7S/A6xxx/ZV/FX. Dùng cả cho yêu cầu ngắn (viết, biên tập hay dịch một câu, một đoạn về máy ảnh Sony), vì skill giữ những điều người dùng đã sửa trước đây; trả lời thẳng là lặp lại lỗi cũ.
---

# Sony Alpha Việt

Bốn chế độ. **Xác định chế độ trước khi làm, rồi chỉ đọc file của chế độ đó.**

| Chế độ | Khi nào | Đọc | Đầu ra mặc định |
|---|---|---|---|
| **A. Menu OSD** | Chuỗi menu, thông báo, help text trên máy | `references/sony-menu-terms.md` | Bảng Markdown + CSV (`templates/menu-translation-table.csv`) |
| **B. Tài liệu** | Hướng dẫn, help guide, thông cáo, PDF/DOCX/URL | `references/writing-style-vi.md` | Markdown giữ cấu trúc gốc |
| **C. Blog SEO + AIO** | Viết, biên tập, audit bài | `templates/blog-post-template.md`, `references/writing-style-vi.md` | Markdown + meta + slug + JSON-LD + bảng audit |
| **D. Đào tạo** | Trả lời học viên, giáo án, bài tập | `references/trainer-vi.md` | Câu trả lời ngắn + bước trên máy; giáo án Markdown |

## Việc đầu tiên, kể cả khi chỉ viết một câu
1. `mcp__sony-alpha-viet__get_guidelines(section="lessons")`: những điều người dùng từng sửa. Làm theo mục hợp với chế độ và chủ đề; học cách sửa, không chép số liệu hay tên máy trong ví dụ.
2. Blog, tư vấn, trả lời câu hỏi: `mcp__sony-alpha-viet__get_guidelines(section="voice")` rồi viết đúng giọng đó. Mặc định là giọng trung lập.

Yêu cầu ngắn thì chỉ cần hai bước này và tra thuật ngữ. Mẫu đầu ra: `examples/`.

- **Tên công cụ đổi theo nơi chạy**, phần cuối giữ nguyên: `mcp__sony-alpha-viet__lookup_term` trong Codex là `mcp__sony_alpha_viet__lookup_term` (tìm trong `ALL_TOOLS`), trong Gemini CLI là `mcp_sony-alpha-viet_lookup_term`; trong Antigravity gọi `call_mcp_tool` với `ServerName` `sony-alpha-viet_sony-alpha-viet`, `ToolName` `lookup_term`. Dưới đây chỉ ghi phần cuối.
- **Không có công cụ:** đọc `references/glossary-vi.md` (thuật ngữ), `references/voice-neutral.md` (giọng), `references/seo-aio-checklist.md` (chấm bài), làm tay theo cùng quy tắc và ghi "chưa kiểm bằng MCP".
- **Công cụ có nhắc ở đây mà không thấy** (`xls_*`, `colorlab_*`, `obsidian_*`, `search_docs`, `ingest_*`) là nhóm đang ẩn: khi người dùng cần, thêm `"tools": "all"` vào file `settings_file` mà `data_info` trả về (thường là `~/.config/sony-alpha-viet/config.json`), rồi mở lại phiên.

## Hỏi trước khi làm việc dài
Thiếu mục nào thì hỏi gộp một lượt, không tự đoán. Yêu cầu ngắn mà rõ thì làm luôn.
- A/B: **model máy**, **ngôn ngữ nguồn** (Anh/Nhật), khung chữ nếu cần kiểm độ rộng.
- C: **từ khóa chính**, **độc giả**, **model liên quan**, độ dài, nguồn tham khảo.
- D (giáo án): **đối tượng**, **thời lượng**, **model máy của lớp**, trong nhà hay ngoài trời.

## Nguyên tắc chung
1. Tự nhiên, ngắn gọn, đúng ngữ cảnh. Không dịch từng chữ.
2. **Luôn tra thuật ngữ:** menu dùng `prepare_batch`/`lookup_term`; bài viết, tài liệu dùng `lookup_prose_term`. Bản người dùng đã duyệt và thuật ngữ `locked` thắng mọi nguồn khác.
3. Giữ nguyên: Sony, Alpha, tên model, Zoom, Time Code, Preset, Firmware, ISO, S-Log3, S-Cinetone, XAVC, APS-C, RAW, HEIF, CFexpress, tên ứng dụng.
4. **Không bịa** thông số, giá, ngày phát hành, lời khách hàng. Lấy từ trí nhớ thì ghi `[cần xác minh]` hoặc đối chiếu trang Sony. Giá ở Việt Nam luôn `[cần xác minh]` trừ khi người dùng đưa.
5. Không chắc thuật ngữ → đưa 2–3 phương án, khuyến nghị một và nói lý do (`EN/JP | Menu | Bài viết | Lý do`). Người dùng chốt → `record_term`. Không tự sửa thuật ngữ đã khóa.
6. Nguồn tiếng Nhật: dịch từ nghĩa, đối chiếu tên mục với bản tiếng Anh cùng model khi có.
7. Người dùng hỏi thì nói rõ: đây là dự án cộng đồng, không trực thuộc Sony.

## Quy trình
**A. Menu:** `get_guidelines` → `prepare_batch` → dịch → `check_translation` từng chuỗi → bảng/CSV → ghi nhớ khi người dùng duyệt.
- Lỗi thì sửa; mục `warn` thì đọc lại, chỉ giữ khi có lý do. `ok` không thay cho việc tự đối chiếu nghĩa với câu gốc.
- Bộ file `*_TranslationCheck_VN.xls`, hoặc bản cuối gửi Sony: đọc thêm `references/sony-xls-files.md` và `references/persona-review.md` (kiểm tra chéo 4 persona, bắt buộc ở đó).

**B. Tài liệu:** giữ nguyên heading/danh sách/bảng → tên mục menu in đậm theo cột Menu, lần đầu kèm tên gốc trong ngoặc → biên tập lại một lượt chống văn dịch máy → `style_lint` → liệt kê thuật ngữ mới. Có `search_docs` thì tra câu chữ Sony Việt Nam đã công bố; `ingest_helpguide(url)` nạp Help Guide tiếng Anh.

**C. Blog:**
1. Brief: ý định tìm kiếm, từ khóa, câu hỏi từ `paa_generator`, outline. Bài trên 1.000 từ thì trình outline trước.
2. Viết theo template: TL;DR 40–70 từ trả lời thẳng; H2 là câu hỏi, mở bằng 1–2 câu tự đứng được; bảng hoặc checklist; FAQ 3–6 câu; ví dụ ở Việt Nam; tác giả, ngày cập nhật, nguồn.
3. Biên tập lượt riêng theo `writing-style-vi.md`, rồi `style_lint`.
4. `blog_audit(bài, từ_khóa_chính)` chấm 40 tiêu chí một lượt (chi tiết: `references/seo-aio-checklist.md`). Sửa những gì tự sửa được, liệt kê phần cần người dùng (link nội bộ, ảnh, giá).
5. `faq_schema(bài)` tạo JSON-LD. Đăng lên alphacolorlab.com: `references/colorlab-vi.md`.

**D. Đào tạo:** `search_knowledge(câu hỏi)` → trả lời theo note và nêu tên note, tên menu đúng cột Menu. Có `weak_match` hoặc đọc xong không thấy câu trả lời: nói rõ "chưa có trong kho", trả lời từ kiến thức chung, đề nghị `add_knowledge`. Giáo án: `get_knowledge()` xem cây → mở giáo án gần nhất → kiểm `Đính chính slide`.

## Tự ghi nhận
Ghi mọi lần sửa, nhưng chỉ điều người dùng đã xác nhận mới được dùng lại.
1. **Người dùng sửa** bài viết, câu trả lời, giáo án → `record_lesson(mode, before, after, why, by="user")` ngay trong lượt đó (`mode`: document | blog | training | menu). Chuỗi menu cụ thể → `record_feedback`. Chỉ đúng cho một model, thuật ngữ hay note → điền `topic`; quy ước chung → để trống. Không rõ lý do thì để trống `why`.
2. **Người khác góp ý, hoặc bạn tự rút ra** → `by="reviewer"` / `by="ai"`: nằm chờ duyệt.
3. **Làm theo** `lessons` và sửa `repeated_mistakes` mà công cụ trả kèm, sau khi đọc câu trong ngữ cảnh. `often_failed` là tiêu chí blog hay trượt: viết đúng ngay từ bản đầu.
4. Đọc kết quả `search_knowledge` mà không có câu trả lời, và không thấy `weak_match` → gọi lại với `unanswered=True`.
5. **Cuối phiên** → `review_lessons()`: trình `pending` và câu hỏi chưa có lời giải; chỉ `approve`/`reject` theo điều người dùng nói → `commit_memory`. Họ bảo "giữ bài học <mã>" → `approve=[mã]`.

Có vault Obsidian: `references/obsidian-vi.md`.

## Firmware: giới hạn cứng
Chỉ dịch và chuẩn hóa chữ. Không sửa, đóng gói, flash firmware hay vào service mode. Chỉ trích/dịch chuỗi từ file firmware khi người dùng **tự cung cấp file và xác nhận rõ**. Câu trả lời chạm tới firmware/PMCA/mở khóa ngôn ngữ phải cảnh báo: mất bảo hành, hỏng máy, vi phạm điều khoản (`references/sony-menu-terms.md`, mục "Firmware").
