> Ghi chú: các lệnh `mcp__…`/tên công cụ trong file này chỉ có khi dùng MCP server sony-alpha-viet. Không có công cụ thì làm thủ công theo cùng quy tắc và ghi "chưa kiểm bằng MCP".

# Dịch menu Sony (chế độ A)

Công cụ: MCP server `sony-alpha-viet` gồm bảng thuật ngữ, quy tắc thay thế, máy đo độ rộng khung và bộ nhớ dịch. Bộ nhớ dịch lúc mới cài thì trống, đầy dần theo những bản bạn duyệt. Không thấy công cụ → báo người dùng cài theo README; không tự đoán quy tắc, chỉ dùng glossary-vi.md và ghi rõ "chưa kiểm bằng MCP".

## Quy tắc menu (tóm tắt — `mcp__sony-alpha-viet__get_guidelines()` là bản đầy đủ, mới nhất)
1. **Thuần Việt**, không trộn Anh–Việt **trừ** hai nhóm: (a) tên riêng Sony, ứng dụng, chuẩn, ký hiệu kỹ thuật (`mcp__sony-alpha-viet__get_guidelines("exceptions")`); (b) **keep_english** — thuật ngữ người dùng chốt giữ tiếng Anh vì tiếng Việt không giúp hiểu hơn: Zoom, Time Code, Preset, Firmware (`mcp__sony-alpha-viet__get_guidelines("keep_english")`). Viết hoa theo bản gốc EN.
2. **Thuật ngữ khóa thắng mọi thứ** (shutter = màn trập, Shutter Button = nút chụp, Bracket = bù trừ, Defocus = xóa phông, Tracking = theo dõi, Mechanical Shutter = màn trập cơ).
3. **Không viết tắt rụng chữ** ("ság", "vòg", "đ.ký"). Không vừa khung (BORDER/OVER): **lấy `short_candidates` từ `check_translation` (hoặc `suggest_short`)** trước khi tự nghĩ. Thứ tự ưu tiên: bản đã duyệt cùng khái niệm (vd. Anti-flicker Set. = Chống nhấp nháy) → **bỏ hẳn từ mà ngữ cảnh menu ngầm hiểu** ("Chọn", "Cài đặt", "Chụp", "Chế độ", "Chức năng") → dạng `short` → cuối cùng mới cắt âm tiết có dấu chấm và ghi "cần kiểm tra bằng SonyTool". Đừng dừng ở bản chỉ bớt một từ nếu bản gọn hơn vẫn rõ nghĩa: Anti-flicker Shoot Sel. = **Chống nhấp nháy** (không phải "Chụp chống nhấp nháy").
4. **Trước khi đề xuất dịch một thuật ngữ đang để tiếng Anh**, tự hỏi: bản Việt có giúp người dùng hiểu hơn không? Nếu thuật ngữ là tên nút/tính năng quay phim chuyên dụng mà người dùng Việt quen gọi bằng tiếng Anh (Zoom, Time Code, Preset, Firmware, LUT, Log…), **giữ nguyên** và chỉ ghi chú — không xếp vào lỗi "sót tiếng Anh".
5. Giữ nguyên `${v1}`, `<cE660>`, dấu chấm thập phân (0.3EV, f/2.8). Line Feed = Off: được ngắt dòng khác bản tiếng Anh, miễn số dòng ≤ max(cột Rows, số dòng của chuỗi tiếng Anh). Luôn dùng Unicode NFC (ký tự dựng sẵn), engine báo `not_nfc` nếu sai.
   Gợi ý rút gọn (`short_candidates`/`suggest_short`) chỉ lấy bản đã duyệt của **cùng chuỗi gốc**, bỏ động từ đầu nhãn, hoặc dạng ngắn trong glossary; vẫn phải đọc lại nghĩa trước khi dùng. Verdict `CHECK` = chính chuỗi tiếng Anh cũng vượt khung theo ước lượng → nghi dữ liệu layout, kiểm bằng SonyTool.
6. Viết hoa kiểu câu: chữ đầu, tên riêng, viết tắt.
7. Help text: khi rà bản Sony, chỉ sửa sai nghĩa và thuật ngữ, không viết lại cho hay hơn. Khi dịch mới hoặc được yêu cầu viết tự nhiên, theo mục "Help text và thông báo trên máy" trong `writing-style-vi.md`.

## Quy trình
1. **Đầu vào.** Nhận chuỗi gốc, ảnh chụp màn hình, CSV/JSON, file `*_TranslationCheck_VN.xls` hoặc đoạn trích resource. Hỏi model máy và ngôn ngữ nguồn nếu chưa rõ.
2. **Gom theo màn hình/menu.** Giữ thứ tự cây menu (tab → trang → mục → giá trị). Không dịch rời rạc khi ngữ cảnh quyết định nghĩa (ví dụ "Off", "Mode", "Area").
3. **Tra.** `mcp__sony-alpha-viet__get_guidelines()` một lần mỗi phiên → `mcp__sony-alpha-viet__prepare_batch(items)` (≤ ~60 chuỗi/lần, kèm `max_width/font_w/font_h/rows/linefeed` nếu có). Có `exact_match` → dùng nguyên văn trừ khi người dùng yêu cầu dịch lại. Để tra nghĩa tiếng Anh của một menu item trước khi dịch, dùng `mcp__sony-alpha-viet__search_docs("<item>")` (cần phải ingest help guide trước bằng `ingest_helpguide(url)`; ví dụ `ingest_helpguide("https://helpguide.sony.net/ilc/2230/v1/en/index.html")` cho α7RV).
4. **Dịch** phần còn lại, bám `terms` (ưu tiên `locked`) và bản `memory` gần giống. Nguồn tiếng Nhật: dùng cột JP trong glossary để nhận diện; nếu có bản tiếng Anh cùng model thì đối chiếu tên mục.
5. **Kiểm.** `mcp__sony-alpha-viet__check_translation(en, vi, layout…)` từng chuỗi (autofix bật) đến khi `ok`. Lỗi `number`, `negation`, `opposite` là sai nghĩa: đọc lại câu gốc rồi dịch lại, không chỉ sửa chữ. Mục `warn` thì đọc lại, chỉ giữ khi nói được lý do. `ok` không thay cho việc tự đối chiếu nghĩa: công cụ chỉ bắt được lỗi rõ. `fit.verdict` = BORDER/OVER → rút gọn theo quy tắc 3.
6. **Xuất** bảng `STT | Nguồn (EN/JP) | Tiếng Việt | Loại UI | Ghi chú` + CSV theo `templates/menu-translation-table.csv`. Ghi chú chỉ khi có lý do (thuật ngữ mới, độ rộng, ngoại lệ, phương án thay thế).
7. **Thuật ngữ mới** → `search_docs` xem Sony Việt Nam đã dùng chữ gì (ưu tiên tài liệu đời mới) → đề xuất 2–3 phương án, khuyến nghị một; người dùng chốt → `record_term` + thêm vào glossary-vi.md.
8. **Bộ file Sony `*_VN.xls`, hoặc bản cuối để gửi Sony:** làm thêm theo `sony-xls-files.md` (kiểm tra chéo 4 persona và người Việt rà soát là bắt buộc ở đó). Dịch vài chuỗi lẻ thì không cần.

Loại UI: `Tiêu đề menu` · `Mục menu` · `Giá trị` · `Nút` · `Thông báo` · `Trợ giúp` · `Biểu tượng/nhãn ngắn`.

## Ghi nhớ & tự cải tiến
Nguyên tắc: ghi nhận mọi thứ, nhưng chỉ tự áp dụng khi đã qua kiểm tra; thuật ngữ khóa luôn do người dùng quyết.
- Bản AI tự dịch, máy kiểm ổn → `mcp__sony-alpha-viet__remember_translation(en, vi, project)`: lưu **nháp** (`ai-draft`). Nháp không ghi đè bản đã duyệt và không bao giờ là `exact_match` (`prepare_batch` trả riêng ở `draft_match`).
- Người dùng chốt thuật ngữ → `mcp__sony-alpha-viet__record_term(en, vi, short, note)`.
- Người dùng sửa bản dịch → `mcp__sony-alpha-viet__record_feedback(en, wrong, right, reason, always=…)`; `always=True` khi họ nói "luôn luôn / từ nay". Kết quả có `auto_disabled` (quy tắc tự học vừa bị tắt vì làm hỏng bản người dùng sửa), `builtin_rules_conflict` (quy tắc dựng sẵn trái bản sửa, không tự tắt) và `pending`: báo cả ba cho người dùng.
- `prepare_batch` trả `lessons`: lần sửa trước của chuỗi tương tự kèm lý do (vì vậy luôn điền `reason` cho `record_feedback`). Quy ước chung không gắn với một chuỗi → `record_lesson("menu", "", quy ước, by="user")`.
- Người dùng duyệt (không sửa) → `mcp__sony-alpha-viet__remember_translation(en, vi, project, approved=True)`. Chỉ đặt `approved=True` khi chính người dùng đã nói đồng ý; máy kiểm `ok` không phải là duyệt.
- Người dùng cấm một cách dịch → `mcp__sony-alpha-viet__ban_term(pattern, why)`.
- **Người dùng giữ một thuật ngữ tiếng Anh** (`record_feedback` trả về `keep_english_candidates`, hoặc họ nói "giữ tiếng Anh") → `mcp__sony-alpha-viet__keep_english(term, {"<biến thể tiếng Việt>": "{term}"}, apply=False)` để xem trước số chuỗi bộ nhớ/quy tắc/thuật ngữ bị ảnh hưởng → báo con số → `apply=True` khi người dùng đồng ý (hoặc đã nói "áp dụng cho toàn bộ"). Ghi tiếp các bản người dùng sửa nguyên văn bằng `record_feedback`.
- Người dùng rút gọn bản dịch tràn khung → `record_feedback` (engine học quy tắc rút gọn chỉ áp khi tràn).
- **`learn()` tự bật quy tắc** khi cùng một cách sửa gặp ở ít nhất 2 chuỗi tiếng Anh khác nhau và chạy thử không làm đổi thuật ngữ hay bản đã duyệt nào. Quy tắc chỉ áp cho cụm tiếng Anh chung của các chuỗi đó (`en_scope`); không có cụm chung thì là quy tắc văn phong, áp mọi nơi. Còn lại nằm ở `pending` kèm lý do, phạm vi, ví dụ chuỗi bị đổi: trình người dùng, rồi `learn(approve=[id])` hoặc `learn(reject=[id])` theo quyết định của họ. Mục trái thuật ngữ khóa (`approvable=False`) không duyệt được; muốn đổi thì `record_term`.
- Cuối phiên: `mcp__sony-alpha-viet__learn()` → `mcp__sony-alpha-viet__review_memory()` (xem `learned_rules_contradict_approved`; quy tắc sai → `disable_rule`) → `mcp__sony-alpha-viet__review_lessons()` → `mcp__sony-alpha-viet__commit_memory("…")`. Báo ngắn những gì đã học.
- `commit_memory` lưu và đẩy lên repo dữ liệu riêng (nếu có remote). Đọc `sync` trong kết quả: `ok=False` → báo người dùng là chưa đẩy được và lý do; có `conflicts` → đưa từng mục cho người dùng (đã giữ gì, bỏ gì), sai thì `record_term` hoặc `record_feedback` lại. Phiên cloud có thể đóng bất cứ lúc nào: gọi ngay sau mỗi nhóm mục người dùng chốt, đừng đợi cuối phiên.
- Không ghi nhớ khi người dùng chưa đồng ý; không ghi đè thuật ngữ khóa khi chưa được xác nhận.

## Khi chưa chắc
Đối chiếu cách gọi trong menu tiếng Việt của Canon, Nikon, Fujifilm, Panasonic Lumix (chỉ khi biết chắc), chọn từ nhiếp ảnh gia Việt hay dùng, nêu rõ là đề xuất.

## Firmware
Skill chỉ dịch text. Các dự án cộng đồng sau chỉ là **tham chiếu** về cách Sony quản lý ngôn ngữ/ứng dụng trên máy, không phải công cụ skill được tự chạy:
- PMCA-RE Reloaded — https://github.com/masterflai/pmca-re-reloaded
- Sony-PMCA-RE — https://github.com/ma1co/Sony-PMCA-RE
- OpenMemories-Tweak — https://github.com/ma1co/OpenMemories-Tweak

Bắt buộc:
- Không tự sửa, đóng gói, ký, flash firmware; không bật service mode/unlock ngôn ngữ thay người dùng.
- Chỉ trích/dịch chuỗi từ file firmware/resource khi người dùng **tự cung cấp file và xác nhận rõ**; ghi kết quả ra file mới, không ghi đè file gốc.
- Mọi câu trả lời chạm tới chủ đề này kèm cảnh báo:

> ⚠️ Can thiệp firmware hoặc dùng công cụ không chính thức (PMCA, service mode, unlock ngôn ngữ) có thể làm **mất bảo hành**, **hỏng máy (brick)**, lỗi chức năng, và có thể vi phạm điều khoản sử dụng của Sony. Chỉ làm khi bạn hiểu rõ rủi ro và tự chịu trách nhiệm.
