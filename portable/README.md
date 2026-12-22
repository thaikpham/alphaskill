# Dùng Sony Alpha Việt với Gemini, ChatGPT, Meta AI

Gói này giúp các trợ lý AI khác làm việc theo cùng quy tắc với skill trong Claude Code.

| File | Dùng làm |
|---|---|
| `system-prompt.md` | Hướng dẫn hệ thống (khoảng 6.700 ký tự, dưới giới hạn 8.000 của Custom GPT) |
| `knowledge/` | 12 file kiến thức: glossary, bảng thuật ngữ đầy đủ (`glossary-full.md`), quy trình menu, checklist SEO/AIO, văn phong, mẫu bài, mẫu Schema, bài mẫu |
| `../llms-full.txt` | Lõi (khoảng 90 KB): vai trò, quy tắc dịch menu và tài liệu, bảng thuật ngữ, ví dụ dịch. Dùng khi AI chỉ nhận được một link hoặc một file |
| `../llms-blog.txt` | Thêm cho viết blog: bảo vệ Sony, checklist 40 tiêu chí, khung bài, FAQ schema, quy tắc đăng ColorLab |
| `../llms-knowledge.txt` | Thêm cho đào tạo và giáo án: vai trò trainer, kiến thức nền |

`knowledge/` và các file `../llms-*.txt` được sinh tự động từ `skills/sony-alpha-viet/`. Sau khi sửa skill, chạy lại:
```bash
uv run python scripts/build_portable.py
```

## So sánh mức hỗ trợ

| Nền tảng | Quy tắc + glossary | File kiến thức | Công cụ MCP (bộ nhớ dịch, đo độ rộng, chấm SEO tự động) |
|---|---|---|---|
| Claude Code | ✅ | ✅ | ✅ |
| Antigravity CLI (Gemini, tài khoản Google cá nhân) | ✅ | ✅ | ✅ |
| Gemini CLI (gói doanh nghiệp hoặc API key trả phí) | ✅ | ✅ | ✅ |
| Codex (ChatGPT trên máy tính, dòng lệnh) | ✅ | ✅ | ✅ |
| ChatGPT (Custom GPT) | ✅ | ✅ | Khi nối thêm máy chủ (xem [bên dưới](#ứng-dụng-web-và-điện-thoại-kèm-công-cụ)) |
| Gemini app (Gem) | ✅ | ✅ | Khi nối thêm máy chủ, hiện chỉ ở Mỹ |
| Meta AI (AI Studio) | ✅ bản nén 2.000 ký tự, nhớ giữa các chat | ❌ | ❌ |
| Meta AI (dán prompt) | ✅ bản đầy đủ, chỉ trong một chat | ❌ | ❌ |

Không có MCP, trợ lý vẫn dịch và viết theo quy tắc, nhưng **không** có:
- bộ nhớ hàng nghìn chuỗi đã duyệt;
- đo độ rộng chữ trên màn hình máy;
- tự học từ lần sửa;
- đọc/ghi file `.xls` của Sony;
- chấm SEO bằng máy.

Khi đó, hãy kiểm tra lại độ dài meta và số từ.

---

## Codex, Antigravity CLI và Gemini CLI (đầy đủ như Claude Code)

Cần [uv](https://docs.astral.sh/uv/). Codex:
```bash
codex plugin marketplace add thaikpham/alphaskill
```
```bash
codex plugin add sony-alpha-viet@alphaskill
```
Lần mở `codex` kế tiếp, khi thấy "Hooks need review", chọn **Trust all and continue** để bật phần tự học.

Gemini với tài khoản Google cá nhân (miễn phí, AI Pro, AI Ultra) dùng [Antigravity CLI](https://antigravity.google/docs/cli-getting-started); từ tháng 6/2026 Gemini CLI không nhận các tài khoản này nữa:
```bash
agy plugin install https://github.com/thaikpham/alphaskill
```
Lần gọi công cụ đầu tiên, `agy` hỏi quyền: cho phép mọi công cụ của máy chủ này. Cập nhật: gỡ bằng `agy plugin uninstall sony-alpha-viet` rồi cài lại; bộ nhớ nằm ngoài plugin nên không mất.

Gemini CLI, chỉ cho gói Code Assist Standard/Enterprise hoặc API key trả phí:
```bash
gemini extensions install https://github.com/thaikpham/alphaskill
```
Cả ba gồm skill `sony-alpha-viet`, MCP server và phần tự học. Để dùng dữ liệu riêng, ghi đường dẫn vào `~/.config/sony-alpha-viet/config.json` (`{"data": "…"}`), hoặc đặt `SONY_VN_DATA` trước khi chạy `codex`, `agy` hay `gemini`.

## ChatGPT — Custom GPT

Cần gói ChatGPT có quyền tạo GPT.

1. Vào chatgpt.com → **GPTs** → **Create** → tab **Configure**.
2. **Name:** Sony Alpha Việt. **Description:** Dịch menu Sony và viết blog máy ảnh chuẩn SEO/AIO.
3. **Instructions:** dán toàn bộ `system-prompt.md`.
4. **Knowledge:** tải lên 12 file trong `knowledge/`, hoặc `../llms-full.txt` (lõi, đã gộp sẵn). Thêm `../llms-blog.txt` khi viết blog và `../llms-knowledge.txt` khi đào tạo.
5. **Capabilities:** bật Code Interpreter để GPT đếm ký tự meta và số từ chính xác. Bật Web Search nếu muốn đối chiếu thông số.
6. **Conversation starters** gợi ý:
   - Dịch các mục menu này sang tiếng Việt: …
   - Viết blog "…" với từ khóa chính "…"
   - Audit SEO AIO bài viết này

## Gemini app — Gem

1. Vào gemini.google.com → **Gems** → **New Gem**.
2. **Name:** Sony Alpha Việt.
3. **Instructions:** dán `system-prompt.md`.
4. **Knowledge:** tải lên `../llms-full.txt`, thêm `../llms-blog.txt` khi viết blog và `../llms-knowledge.txt` khi đào tạo. Không cần tải cả thư mục `knowledge/`.
5. Lưu, rồi mở Gem để dùng.

## Meta AI

**Cách 1 — Meta AI Studio (khuyến nghị):** tạo một AI riêng, nhớ quy tắc trong Instagram, Messenger và WhatsApp. Xem [`meta-ai-studio/README.md`](meta-ai-studio/README.md). Phần hướng dẫn được nén còn 1.589 ký tự để vừa giới hạn 2.000.

**Cách 2 — dán prompt** (khi AI Studio chưa mở ở nước bạn):

1. Mở cuộc trò chuyện mới tại meta.ai (hoặc trong WhatsApp, Messenger, Instagram).
2. Gửi tin nhắn đầu tiên: `Trong cuộc trò chuyện này, hãy làm theo hướng dẫn sau:` rồi dán toàn bộ `system-prompt.md`.
3. Gửi yêu cầu như bình thường. Nếu cần thuật ngữ ngoài bảng lõi, dán thêm phần liên quan của `knowledge/glossary-full.md`.

Lưu ý:
- Hướng dẫn chỉ có hiệu lực trong cuộc trò chuyện đó.
- Hội thoại dài có thể làm trợ lý "quên" quy tắc. Nhắc lại khi thấy trả lời lệch chuẩn.
- Không có công cụ kiểm tra tự động, nên hãy tự đếm ký tự meta.

## Ứng dụng web và điện thoại, kèm công cụ

Custom GPT và Gem chỉ có văn bản. Muốn ứng dụng tự tra thuật ngữ, đo độ rộng và chấm bài bằng máy thì nối thêm máy chủ MCP. Có hai mức.

**Ai nối được** (theo trang trợ giúp của hãng, tháng 12/2026; điều kiện hay đổi nên xem lại trước khi làm):

| Ứng dụng | Điều kiện để nối máy chủ MCP riêng | Trên điện thoại |
|---|---|---|
| [ChatGPT](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) | Gói Business hoặc Enterprise/Edu | Không, chỉ trên web |
| [Gemini](https://support.google.com/gemini/answer/17209137) | Từ 18 tuổi, ở Mỹ, giao diện tiếng Anh, bật History | Có, sau khi nối trên web |

Chưa đủ điều kiện thì dùng Custom GPT, Gem, hoặc Codex và Antigravity CLI (hai công cụ này không cần nối gì và có đủ tính năng).

### Mức 1: chỉ tra cứu và kiểm tra

Dùng máy chủ công khai, không cần cài, không cần đăng nhập, không ghi nhớ gì:

```
https://api.alphacolorlab.com/mcp
```

- ChatGPT: **Plugins** → dấu **+** → **Add custom MCP server** → dán địa chỉ, chọn không xác thực.
- Gemini: **Settings** → **Connected Apps** → **Custom apps** → dán địa chỉ. Khi hỏi, gõ `@` để chọn ứng dụng.

### Mức 2: dùng bộ nhớ của bạn, có tự học

Máy chủ chạy trên máy của bạn, dữ liệu nằm nguyên ở đó. Ứng dụng nối vào qua một đường hầm HTTPS và phải đăng nhập. Máy phải bật và có mạng trong lúc dùng. Những gì ứng dụng tra ra (kể cả chuỗi menu Sony) sẽ đi qua OpenAI hoặc Google như mọi nội dung bạn gửi cho họ.

1. Mở đường hầm từ một tên miền của bạn về cổng 8765 của máy, ví dụ bằng [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/features/locally-managed-tunnels/create-local-tunnel/). Chỉ đường hầm này nhìn thấy máy chủ; máy chủ không mở cổng ra mạng ngoài.
2. Trong bản clone của repo, chạy (thay bằng tên miền của bạn):
   ```bash
   uv run alphaskill serve --login https://kho.ten-mien-cua-ban.com
   ```
   Lần đầu, lệnh in ra **khóa đăng nhập** và lưu vào `~/.config/sony-alpha-viet/login.key`. Giữ khóa như mật khẩu: ai có khóa thì đọc và sửa được cả kho.
3. Trong ứng dụng, thêm máy chủ như ở mức 1 với địa chỉ `https://kho.ten-mien-cua-ban.com/mcp`, chọn OAuth.
4. Trang đăng nhập hiện ra, dán khóa vào. Chỉ dán khi chính bạn vừa bấm nối.
5. Dán `system-prompt.md` vào phần hướng dẫn của Project, GPT hoặc Gem để ứng dụng biết quy trình.

Cách hoạt động:
- Có đủ công cụ ghi nhớ (`record_lesson`, `record_feedback`, `learn`…). ChatGPT hỏi lại trước mỗi lần ghi.
- Điều đã học được tự đẩy lên repo dữ liệu riêng trong vòng một phút.
- Không có công cụ đọc file `.xls`, Obsidian hay nạp tài liệu: chúng cần file trên máy, và máy chủ này không mở đường dẫn hay địa chỉ web nào do người gọi đưa.
- Đăng xuất mọi ứng dụng: xóa `login.key` rồi chạy lại.
- Ứng dụng bị từ chối khi nối: lệnh in ra tên miền của ứng dụng đó; nếu đúng là của bạn, chạy lại với `--app <tên-miền>`.

> ⚠️ Không đưa `alphaskill serve --http` ra Internet kèm dữ liệu riêng: chế độ đó không có đăng nhập.

## Giữ các nền tảng đồng bộ

Nguồn duy nhất là `skills/sony-alpha-viet/`.
1. Khi chốt thuật ngữ mới, sửa `references/glossary-vi.md`.
2. Không sửa tay `glossary-full.md` hay mục Bảng thuật ngữ: chúng sinh từ `data-sample/glossary.json`.
3. Chạy `scripts/build_portable.py`.
4. Tải lại `system-prompt.md` và các file `../llms-*.txt` lên Custom GPT và Gem.
