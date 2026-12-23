# Changelog

## 1.16.0 — 2026-12-23
- Chạy tốt trên Windows và macOS. CI nay kiểm cả ba hệ điều hành.
  - `alphaskill info` và các lệnh khác không còn dừng vì chữ Việt trên cửa sổ dòng lệnh của Windows.
  - Phần tự học chạy bằng `uv` thay cho `python3`, thứ mà phần lớn máy Windows không có. **Codex sẽ hỏi lại "Hooks need review" một lần:** chọn Trust all and continue.
- Đo độ rộng chữ cho cùng kết quả trên mọi máy. Trước đây máy Mac đời mới và API công khai thiếu font nên chỉ ước lượng, có dòng lệch tới 25%. Không còn cần thư viện Pillow.
- Mỗi phiên bản được phát hành thành GitHub Release sau khi CI đạt, nên có thể quay lại bản cũ. Gemini CLI luôn cài bản phát hành mới nhất: trước đây người mới nhận bản 1.3.1.
- Hai phiên mở cùng lúc ngay lần cài đầu tiên không còn dùng hai khóa khác nhau.
- API công khai không còn ghi địa chỉ từng yêu cầu vào nhật ký, vì địa chỉ đó chứa chữ người dùng gửi.
- Thêm [hướng dẫn tiếng Việt cho người mới](docs/bat-dau.md), [quyền riêng tư](PRIVACY.md), [bảo mật](SECURITY.md), phiếu phản hồi và kế hoạch thử với 10–20 người.
- `data_info` cho biết phiên bản đang chạy.

## 1.15.0 — 2026-12-23
- Giọng viết nay là một thiết lập. Mặc định là **trung lập**: nêu cả điểm yếu, so sánh các hãng bằng dữ kiện, không kết bài bằng khẩu hiệu. Giọng thương hiệu Sony vẫn còn: `"voice": "sony"` trong `~/.config/sony-alpha-viet/config.json`.
  - Máy đang dùng bộ dữ liệu riêng đầy đủ (alphaskill-data) giữ nguyên giọng Sony và mọi công cụ, không cần làm gì.
  - API công khai và các file `llms-*.txt`, `portable/` dùng giọng trung lập.
- `blog_audit` chặn mức Đạt khi có "số 1", "tốt nhất thị trường", "duy nhất" mà không có nguồn trong câu, ở cả hai giọng.
- Nhẹ hơn cho người mới: chỉ hiện 35 công cụ; nhóm file `.xls` của Sony, ColorLab, Obsidian, tài liệu Sony bật bằng `"tools"`. Chữ mà AI phải đọc trước khi dịch menu giảm từ khoảng 63.000 xuống 16.500 ký tự, mô tả công cụ từ 29.000 xuống 17.600.
- Hướng dẫn cho bộ file `.xls` và Obsidian tách thành file riêng; kiểm tra chéo 4 persona chỉ còn bắt buộc với bản gửi Sony.
- Lệnh mới `alphaskill config`.

## 1.14.0 — 2026-12-23
- `check_translation` bắt thêm bản dịch đọc xuôi nhưng sai nghĩa: sai số ("2.0 sec" → "20 giây"), mất hoặc thừa phủ định, nghĩa trái ngược ("Enable" → "Tắt"), không có dấu tiếng Việt, còn nguyên tiếng Anh. Nhãn trùng một thuật ngữ mà dịch khác thì có cảnh báo kèm bản dịch trong bảng.
  - Đo trên 19.500 chuỗi giao diện do người dịch: 0,2–0,5% bị báo lỗi, phần lớn là danh sách từ khóa tìm kiếm và câu số ít thay "1" bằng biến; số còn lại đa phần là bản dịch sai thật. Bản dịch bạn đã duyệt không bị hỏi lại.
  - Máy chỉ bắt được lỗi rõ. `ok` không thay cho việc đọc lại câu gốc.
- Kho kiến thức báo rõ khi không có câu trả lời: "chụp trăng" không còn khớp với "cân bằng trắng", "A7 V" không còn khớp với "A7". Trên 50 câu hỏi để riêng: nhận ra 20/25 câu kho chưa trả lời được (trước là 9), không báo nhầm câu nào đã có. API công khai cũng báo.

## 1.13.0 — 2026-12-23
- Không mất bản dịch khi mở nhiều phiên: mỗi lần ghi đều khóa thư mục dữ liệu và đọc lại phần phiên khác vừa ghi. Khóa đồng bộ nay chạy cả trên Windows.
- File dữ liệu hỏng không còn làm máy chủ không khởi động được: giữ bản hỏng ở `<tên file>.broken-<giờ>`, bỏ đúng những dòng hỏng, lấy lại file JSON từ lần commit tốt gần nhất, và báo ngay đầu phiên.
- Thư mục dữ liệu có sẵn nhưng trống (repo riêng vừa clone) nay dùng thuật ngữ của plugin; trước đây chạy với 0 thuật ngữ mà không báo.
- `colorlab_article`, `colorlab_html` và `colorlab_pack` không còn treo khi bài có dòng hashtag (`#SonyAlpha`) hoặc gạch đầu dòng trống.
- API công khai: một yêu cầu không còn làm nghẽn mọi người. Có giới hạn kích thước (413) và số lần gọi mỗi phút (429), các lượt gọi chạy song song, và máy chủ tự khởi động lại nếu bị treo 30 giây.
- `search_knowledge` nhanh gấp ba: ghi chú chỉ đọc lại khi file đổi.

## 1.12.0 — 2026-12-22
- Gói cho Antigravity CLI (`agy`), nơi tài khoản Google cá nhân dùng Gemini từ tháng 6/2026: `agy plugin install https://github.com/thaikpham/alphaskill`. Đủ công cụ, chung bộ nhớ, có tự học.
  - Nhắc ghi lại khi người dùng vừa sửa: hook ghi tên công cụ sau mỗi lần gọi và đối chiếu ở cuối lượt.
  - Antigravity không báo khi phiên kết thúc, nên máy chủ tự lưu và đẩy bộ nhớ mỗi phút và khi dừng: `sony-alpha-viet-mcp --push`.
- Khi mạng hỏng, việc tự đẩy bộ nhớ không còn bắt công cụ phải chờ (cả ở `alphaskill serve --login`).
- Hướng dẫn ghi rõ Gemini CLI nay chỉ nhận gói Code Assist doanh nghiệp hoặc API key trả phí.

## 1.11.0 — 2026-12-22
- Chạy trên cả ba AI: Claude, GPT (Codex) và Gemini (Gemini CLI), chung một bộ nhớ trên cùng máy.
  - Codex: thêm `.codex-plugin/`. Trước đây cài được nhưng máy chủ công cụ không khởi động, vì Codex không thay biến đường dẫn trong tham số.
  - Gemini CLI không còn tự chặn extension từ lần mở thứ hai: môi trường Python nay nằm ngoài thư mục extension. Máy đang bị chặn cần gỡ rồi cài lại một lần.
  - Tự học ở cả ba: nhắc ghi lại khi người dùng vừa sửa, và tự đẩy lên repo dữ liệu riêng khi phiên kết thúc. Codex hỏi có tin hai hook này không ở lần mở đầu tiên.
  - Mỗi công cụ ghi rõ là đọc hay ghi. Trước đây Codex ở chế độ mặc định chặn cả việc tra thuật ngữ, và ChatGPT hỏi lại mỗi lần gọi.
  - Dòng đầu hướng dẫn của máy chủ nói rõ khi nào dùng skill, vì đó là thứ duy nhất Codex đưa cho mô hình.
- `alphaskill eval --ai gpt|gemini`: chấm GPT và Gemini trên chính những lỗi bạn đã sửa, có và không có skill. `last_eval` trong `alphaskill score` nay có một mục cho mỗi AI.
- `alphaskill serve --login URL`: máy chủ có đăng nhập cho ứng dụng ChatGPT, Gemini, Claude, dùng dữ liệu của bạn ngay trên máy bạn. Hướng dẫn và điều kiện: `portable/README.md`.
- Tài nguyên `references/` và `templates/` của máy chủ chỉ mở file trong đúng thư mục đó.

## 1.10.0 — 2026-12-22
- Tổng kết hằng tuần (giai đoạn 5), không gọi model:
  - `alphaskill tidy`: gộp bài học trùng, bỏ bài cũ, bài trái với bài mới hơn và bài chờ duyệt quá lâu. Mặc định chỉ xem trước; không xóa bài nào.
  - `data-workflow/tidy-lessons.yml`: workflow mẫu cho repo dữ liệu riêng, mỗi tuần mở một PR để duyệt.
  - `alphaskill share`: ghi bài học ra file để người dùng tự gửi, không kèm chuỗi menu; `--import` nhận file của người khác vào hàng chờ duyệt.

## 1.9.0 — 2026-12-22
- Kho kiến thức thêm sáu ghi chú đào tạo: Chụp pháo hoa, Chụp dải Ngân Hà, Đồng bộ tốc độ cao HSS, Vệ sinh cảm biến, Chọn ống kính chân dung, Thẻ nhớ quay 4K. Thông số máy lấy từ Sony Help Guide.

## 1.8.1 — 2026-12-22
- `blog_audit` không còn cho 100 điểm khi bài có lỗi nặng. Bốn lỗi sau chặn mức Đạt:
  - câu đặt đối thủ trên Sony, nhận cả tên máy ("Canon R6 II … tốt hơn A7 IV"), không chỉ tên hãng;
  - số megapixel trái với ghi chú trong kho kiến thức;
  - số liệu hiệu quả không có nguồn ("chính xác 94%");
  - lời kể vô danh ("Thợ cưới ở HCM kể: …").
- `obsidian_audit_note` liệt kê cùng bốn lỗi này ở mục "Câu cần sửa".
- `sony-core-principles.md`: thay ví dụ sai hoặc không nguồn bằng số liệu có link; không bịa lời kể khách hàng.

## 1.8.0 — 2026-12-22
- Đo mức thông minh (giai đoạn 4):
  - `alphaskill score` và `score` trong `review_lessons`: tỷ lệ lỗi đã sửa bị lặp lại, tỷ lệ bản dịch đạt ngay lần đầu, số câu hỏi kho chưa trả lời được, 30 ngày này so với 30 ngày trước. Miễn phí, tính từ nhật ký thật.
  - `alphaskill eval`: mỗi lần sửa đã duyệt thành một bài kiểm tra, chạy bằng `claude plugin eval` có và không có skill; thêm bài giấu chuỗi đã duyệt khỏi bộ nhớ rồi hỏi lại như chuỗi mới. Bài kiểm tra chỉ nằm trong thư mục tạm; kết quả tổng kết lưu ở dữ liệu riêng (`evals.jsonl`).
  - `evals/`: bộ kiểm tra nhỏ, công khai, chạy trên dữ liệu mẫu.
- Sửa theo kết quả đo: skill được gọi cả với yêu cầu ngắn (viết, biên tập một câu), và luôn đọc bài học của người dùng trước khi viết (`get_guidelines(section="lessons")`).

## 1.7.0 — 2026-12-22
- Tự ghi nhận ở cả 4 chế độ (giai đoạn 3):
  - Tool `record_lesson` lưu bản trước, bản sau, lý do, ai sửa. Chỉ điều người dùng xác nhận mới được dùng lại; góp ý của người khác, điều AI tự rút ra và bài học trúng từ cấm nằm chờ. `review_lessons` để duyệt, bỏ và xem những gì hệ thống tự ghi.
  - Server tự ghi câu hỏi kho kiến thức chưa trả lời được, tiêu chí blog mà bản đầu hay trượt, quy tắc bị sửa ngược.
  - `prepare_batch`, `lookup_prose_term`, `style_lint`, `blog_audit`, `paa_generator`, `search_knowledge` trả kèm vài bài học liên quan; `repeated_mistakes` chỉ ra câu từng bị sửa nay quay lại, hoặc cách thay từ đã sửa ở ít nhất 2 câu khác nhau (một lần sửa không làm từ đó thành lỗi ở bài khác).
  - Hook `Stop` nhắc AI một lần khi người dùng vừa sửa mà chưa có gì được ghi. Tắt bằng `SONY_VN_REMIND=0`.
  - Dữ liệu mới (`lessons.jsonl`, `observations.jsonl`) nằm trong thư mục dữ liệu riêng, đồng bộ và gộp giữa các máy; không vào bản công khai. Server chạy `--read-only` không còn trả `LEARNING_LOG.md`.
- Workflow `ColorLab revalidate` đổi thành `API deploy check`: chỉ kiểm API đã có đủ ghi chú. Bỏ bước làm mới `/learn`, vì site không còn endpoint đó và giữ bản ghi chú riêng.
- API công khai: sau khi deploy, Worker thay container đang chạy bằng image mới ngay ở lượt gọi đầu tiên. Trước đây container cũ chạy tiếp tới khi 15 phút không có truy cập, nên API giữ dữ liệu cũ.

## 1.6.0 — 2026-12-22
- Lệnh tổng hợp `alphaskill` (`src/sony_alpha_viet/cli.py`): `serve`, `info`, `agent`, `review-pairs`, `obsidian`, `build`, `export`, `publish`, `check`. Mỗi lệnh gọi lại entry point có sẵn; `export`/`publish` tự lấy thư mục dữ liệu riêng từ `SONY_VN_DATA` hoặc `config.json`, từ chối chạy khi chỉ có dữ liệu mẫu; `check` chạy các bước CI, gồm kiểm phiên bản so với `origin/main`. Lệnh cũ (`sony-alpha-viet-mcp`, `sony-alpha-viet-llama`, `sony-alpha-viet-obsidian`, `python -m sony_alpha_viet.xls.review_pairs`, `scripts/*.py`) giữ nguyên cho plugin, Gemini và Docker.
- README viết lại theo hướng chia sẻ: cài nhanh lên đầu, mục lệnh `alphaskill`, lý do tách dữ liệu riêng; sửa số tool (47, 19 tool ghi), nơi deploy API (Cloudflare), đường dẫn `templates/persona-review/`; bỏ các con số dữ liệu dễ lệch (dùng `alphaskill info`).

## 1.5.1 — 2026-12-22
- `data-sample/`: 46 ghi chú kiến thức và các quyết định thuật ngữ ngày 26/11/2026.

## 1.5.0 — 2026-12-22
- Giữ bộ nhớ và cập nhật tới máy đã cài (giai đoạn 2):
  - Thư mục dữ liệu tự tạo chỉ còn phần người dùng đã học; dữ liệu gốc đọc từ plugin nên cập nhật plugin là có ngay. Bản chép cũ tự tách ở lần chạy đầu, có bản sao lưu bên cạnh. Bộ đầy đủ (alphaskill-data) không đổi.
  - Module `sync.py`, `merge.py`: kéo khi server khởi động, đẩy khi `commit_memory` và khi phiên kết thúc (hook `SessionEnd`), gộp theo từng mục khi hai máy cùng sửa. Tắt bằng `SONY_VN_SYNC=0`.
  - **Đổi hành vi:** `commit_memory` tự đẩy lên remote của repo dữ liệu riêng (`push=False` để chỉ commit); chạy được trên máy chưa cấu hình tên git. `data_info` thêm `sync`, `own_layer`.
  - ID mới của quy tắc tự học và bộ nhớ dịch không còn theo số thứ tự, để hai máy không cấp trùng.
  - `scripts/version.py`: CI chặn khi đổi file đi kèm plugin mà không tăng phiên bản hoặc các manifest lệch số; `publish.sh` tự tăng.
- `core.rebreak`: thử **xuống dòng lại** (cùng chữ) trước khi rút gọn. Line Feed Off giữ ngắt câu sẵn có nếu được, dòng "Khe 1/2" đứng riêng, tránh dòng một chữ; Line Feed On bỏ ngắt dòng thủ công. `suggest_short` đưa phương án này lên đầu; `xls_apply_agreed` dùng nó trước khi coi AGREED là tràn khung (thống kê `rebroken`, AV ghi "Line breaks re-arranged to fit the frame"). Lượt rà 247 dòng cần kiểm SonyTool ngày 26/11/2026: 89 dòng chỉ cần xuống dòng lại. `sony-menu-terms.md` thêm quy trình rút gọn danh sách SonyTool và các quyết định khung hẹp ngày 26/11.
- Vòng tự học an toàn (giai đoạn 1), module `learning.py`:
  - Quy tắc cần ≥ 2 chuỗi tiếng Anh khác nhau, chỉ áp cho cụm tiếng Anh chung (`en_scope`, `en_requires`), và được chạy thử trên glossary cùng bản dịch đã duyệt trước khi bật. Không qua thì nằm ở `learn().pending`; người dùng quyết bằng `learn(approve=…)` / `learn(reject=…)`. Trái thuật ngữ khóa thì không duyệt được.
  - `record_feedback`: `always=True` chỉ xét chính lần sửa đó; người dùng sửa ngược thì quy tắc tự học gây lỗi tự tắt (`auto_disabled`).
  - **Đổi hành vi:** `remember_translation` mặc định lưu nháp `ai-draft`; thêm `approved=True` khi người dùng đã duyệt. Nháp không ghi đè bản duyệt, không là `exact_match`, không vào `consistency_report` và `tm_diff`.
  - **Đổi hành vi:** `locked_term` là lỗi (`ok=False`), không còn là cảnh báo. Quy tắc tự học không được làm mất thuật ngữ khóa có trong chuỗi tiếng Anh.
  - `review_memory` thêm `learned_rules_contradict_approved` và `ai_drafts`. `export_public_data.py` bỏ quy tắc có `en_scope` và trường bằng chứng.
- `xls_apply_agreed` (module `xls/agreed.py`): áp bảng thuật ngữ đã chốt (English, Vietnamese, AGREED) vào cả thư mục `*_VN.xls`, chỉ ghi AN/AU/AV theo quy tắc đã dùng cho bộ ILDC ①–⑧ ngày 26/11/2026: đề xuất mới, `| Review 2:` cho đề xuất cũ, xóa đề xuất khi AGREED trùng bản hiện tại, dòng có thể tràn khung bỏ qua (liệt kê CSV) hoặc ghi kèm "Width to be confirmed with SonyTool". `sony-menu-terms.md` ghi quy trình, gồm cả cách làm trên bản Google Sheets và file gộp EN_JP_VN.
- Thuật ngữ và văn phong từ bảng All Terms (7.826 chuỗi) có trainer Sony sửa, người dùng duyệt 25/11/2026. Áp cho dữ liệu bằng `scripts/migrate_2026_11_25.py <thư mục data>` (chạy lại nhiều lần không sao).
  - Đổi thuật ngữ khóa: Recording Media = **thẻ ghi** (thay quyết định 16/11; Memory Card, Media, Rec. Media Settings vẫn là thẻ nhớ); My Dial = **vòng xoay của tôi**; Developer Tools = **công cụ nhà phát triển**; Mass Storage giữ tiếng Anh (tắt quy tắc r078 "Lưu trữ"); tên tính năng ghép Preset dịch **đặt trước** (Lấy nét/zoom đặt trước, Cân bằng trắng đặt trước), Preset đứng riêng vẫn giữ tiếng Anh.
  - Theo trainer: Program Auto = chương trình tự động; Red Eye Reduction = giảm đỏ mắt.
  - Thêm 31 mục glossary (698 mục), 48 quy tắc thay thế `t25NN` cho help text (Không khả dụng, Nhấn giữ, nhấn nửa nút chụp, chụp cách quãng, khi không có thao tác trong N, tiết kiệm pin, từ SDXC V60 trở lên…). Cấm "phát lại" trừ "tốc độ phát lại" và phát lại âm thanh ghi chú thoại.
  - `writing-style-vi.md` thêm mục "Help text và thông báo trên máy"; `glossary-vi.md` thêm các mục trên và bảng "Đã chốt 25/11/2026".
- README viết lại hoàn toàn bằng tiếng Anh, ngắn gọn và khớp code: 4 chế độ, một nguồn quy tắc cho mọi bề mặt (plugin Claude Code, Gemini CLI, API công khai, link `llms-*.txt`, Custom GPT/Gem, agent Llama), cách dùng quy mô lớn (`xls_review` cả thư mục, kiểm tra chéo 4 persona, `review_pairs`, bộ nhớ tự học, `publish.sh`), bảng 46 tool MCP (28 công khai).
- Chế độ A bắt buộc kiểm tra chéo 4 persona: Sony VN product specialist (Digital Imaging), biên tập viên media ngành ảnh, người dùng Alpha lâu năm, photographer đa hãng. Vòng 1 rà độc lập theo cặp, vòng 2 bỏ phiếu chéo, đổi khi ≥ 3/4, trọng tài chốt phần còn lại; thuật ngữ khóa và bản `user-approved` thắng phiếu persona. Hướng dẫn `references/persona-review.md`, brief mẫu `templates/persona-review/`.
- Kiểm tra bằng người Việt trước khi gửi Sony: `python -m sony_alpha_viet.xls.review_pairs` xuất file 2 cột English | Vietnamese đã lọc trùng (tab "Cần dịch", "Giữ nguyên tiếng Anh") và mapping để áp bản sửa ngược vào mọi dòng.
- Thuật ngữ menu (người dùng duyệt 16/11/2026): Recording Media / Media / Media Card = **thẻ nhớ** (khóa), cấm "phương tiện ghi hình"; Rec. Media Settings = cài đặt thẻ nhớ, Select Playback Media = chọn thẻ nhớ xem lại; Time Code giữ tiếng Anh, trong câu viết "timecode"; ghi chú Shutter: "cửa trập" trong bản Sony là lỗi thuật ngữ (AU = F).
- Một link cho AI: `llms-full.txt` (lõi, khoảng 90 KB) và các phần bổ sung `llms-blog.txt`, `llms-knowledge.txt`; `llms.txt` là mục lục. Sinh bằng `scripts/build_portable.py`.
- README viết lại theo quy trình một link.
- `blog_audit`: chấm checklist 40 tiêu chí một lượt, dùng chung bộ phân tích Markdown (`blog/_doc.py`) với `seo_audit`, `aio_audit`, `citation_checker`, `freshness_check`, `brand_voice_checker`. Band: ≥ 80 Đạt, 60–79 Cần sửa, < 60 Thấp; mục bắt buộc 1, 11, 14, 15, 17 không đạt thì không xếp Đạt.
- Bài mẫu `skills/sony-alpha-viet/examples/example-blog-post.md` viết lại: bỏ thông số, giá và ngày chưa kiểm chứng; đạt band Đạt của `blog_audit`.
- Đồng bộ tài liệu với code: 46 tool MCP (28 công khai); `aio_audit` chấm 13 mục AIO máy đo được.
- Lượt humanizer cho blog (chống văn AI): `writing-style-vi.md` mục "Lượt humanizer" với 18 dấu hiệu (cấu trúc "không phải…mà là", câu kết lặp, dàn dựng mở bài, gạch dài, từ AI thổi phồng); `style_lint` kiểm "dash" và "not_x_but_y"; ~15 cụm AI-sounding mới.
- `ingest_helpguide(url)`: nạp Help Guide tiếng Anh từ Sony (HTML) vào kho tài liệu; dùng `search_docs` để tra nghĩa tiếng Anh của menu item trước khi dịch. Docs tự động thêm trường `lang` ("vi" hoặc "en"); `term_report` và Obsidian bỏ qua docs tiếng Anh (không phản ánh cách dùng tiếng Việt).
- Bảo mật: `citation_checker` so khớp domain chính xác (hết nhận nhầm `notsony.com`), chặn IP nội bộ và không theo redirect; link nguồn trong HTML chỉ nhận http/https; MCP server tự bật read-only khi bind ngoài loopback; `colorlab_pack` khôi phục file cũ khi gate vitest fail.
- Trung thực: `aio_audit` bảng phải có dòng `|---|`, FAQ kiểm 40-70 từ mỗi đáp; `freshness_check` bỏ giá/firmware cứng, lấy tháng hiện tại; `paa_generator` bỏ số liệu trong gợi ý; `record_feedback` không còn tự tạo quy tắc sau 2 lần sửa, gọi `learn` để duyệt.
- CI chạy Python 3.10 và 3.13.

## 1.4.0 — 2026-11-05
- API công khai phục vụ toàn bộ kho kiến thức (`knowledge/`); TM và S-number vẫn private.
- `data_info.knowledge_count` cho phép theo dõi đồng bộ kho trên API.
- `scripts/publish.sh`: quy trình một lệnh xuất bản vault (obsidian import → push data → export public → poll API).

## 1.3.1 — 2026-11-05
- Sửa nguyên tắc Sony: A9 III là máy full-frame mirrorless đầu tiên có global shutter; bỏ lý do crop 4K60 chưa công bố. README ghi đúng bản chất `paa_generator` (offline) và `aio_audit` (10 mục, điểm = tỉ lệ đạt).
- API công khai chuyển sang dữ liệu `data-sample/` đã lọc (không còn bộ nhớ dịch Sony); repo dữ liệu chuyển private.
- Trang tra thuật ngữ tại `https://api.alphacolorlab.com/` (trước đây chỉ redirect `/v1`).
- Bỏ workflow flake8 thừa luôn đỏ; README bỏ các tool chưa có (`entity_extractor`, `product_schema`, `speakable_generator`).

## 1.3.0 — 2026-11-03
- API công khai read-only: REST `/v1/<tool>` + MCP Streamable HTTP `/mcp` trên Vercel (`api/index.py`).
- Xuất bài cho Alpha ColorLab: `colorlab_article`, `colorlab_html`, `colorlab_pack`.
- Dữ liệu tách sang repo riêng, gắn submodule `data/`.

## 1.2.0 — 2026-11-03
- AIO-first 35 tiêu chí; 5 tool mới: `aio_audit`, `paa_generator`, `citation_checker`, `freshness_check`, `brand_voice_checker`.
- Nguyên tắc "Luôn bảo vệ Sony" (`sony-core-principles.md`); kho kiến thức cho trainer; cây Obsidian đánh số.
- Sửa cài đặt plugin (`plugin.json`, marketplace), `xls_review`, kiểm tra thuật ngữ khóa.

## 1.1.0 — 2026-11-03
- README cho người dùng cuối; checklist AIO-first.
- Hỗ trợ Gemini CLI, ChatGPT, Gemini app, Meta AI Studio (`portable/`); agent Llama qua Ollama.

## 1.0.0 — 2026-11-02
- Skill `sony-alpha-viet` + MCP server: dịch menu Sony (bộ nhớ dịch, đo khung, Excel ILDC), blog SEO/AIO, Obsidian.
