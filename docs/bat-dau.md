# Bắt đầu với Sony Alpha Việt

Hướng dẫn cho người mới, khoảng 10 phút. Dự án cộng đồng, không trực thuộc Sony.

## 1. Chọn cách dùng

| Bạn đang có | Cách dùng | Có ghi nhớ và đo khung chữ |
|---|---|---|
| Claude Code | [Cài plugin](#claude-code) | Có |
| Codex (gói ChatGPT trả phí) | [Cài plugin](#codex) | Có |
| Tài khoản Google cá nhân | [Antigravity CLI](#antigravity-cli) | Có |
| Chỉ có ứng dụng chat (ChatGPT, Gemini, Claude, Meta AI) | [Dán một link](#chỉ-có-ứng-dụng-chat) | Không |

## 2. Chuẩn bị máy (bỏ qua nếu chỉ dán link)
Cần **git** và **uv**. `uv` tự lo phần Python.

Windows (PowerShell):
```powershell
winget install --id Git.Git
```
```powershell
winget install --id astral-sh.uv
```

macOS (có [Homebrew](https://brew.sh)):
```bash
brew install git uv
```

Linux: cài `git` bằng trình quản lý gói, và `uv` theo [hướng dẫn của Astral](https://docs.astral.sh/uv/getting-started/installation/).

Xong thì **mở lại** cửa sổ dòng lệnh và gõ `uv --version`. Phải thấy một số phiên bản.

## 3. Cài

### Claude Code
```bash
claude plugin marketplace add thaikpham/alphaskill
```
```bash
claude plugin install sony-alpha-viet@alphaskill
```
Mở lại Claude Code, gõ `/mcp`: `sony-alpha-viet` phải báo đã kết nối. Lần đầu mất khoảng một phút để tải thư viện; nếu báo lỗi ngay thì đợi một lát rồi kết nối lại ở màn hình đó.

### Codex
```bash
codex plugin marketplace add thaikpham/alphaskill
```
```bash
codex plugin add sony-alpha-viet@alphaskill
```
Mở `codex`. Khi thấy "Hooks need review", chọn **Trust all and continue**.

### Antigravity CLI
```bash
agy plugin install https://github.com/thaikpham/alphaskill
```
Mở `agy`, gõ `/mcp` để xem đã kết nối chưa. Lần gọi công cụ đầu tiên, cho phép mọi công cụ của máy chủ này.

### Chỉ có ứng dụng chat
Dán câu này, thay phần trong ngoặc:
```
Đọc https://raw.githubusercontent.com/thaikpham/alphaskill/main/llms-full.txt và làm theo. Sau đó: [việc bạn cần]
```
Viết blog thì dùng `llms-blog.txt`, hỏi kiến thức nhiếp ảnh thì dùng `llms-knowledge.txt`.

## 4. Thử ngay
- "Dịch menu Sony sang tiếng Việt: Focus Area, Silent Mode, Anti-flicker Shoot."
- "Chấm bài blog này theo SEO và AIO: …"
- "Học viên hỏi: vì sao ảnh chụp trong nhà bị mờ?"

Bạn sửa câu nào thì cứ nói thẳng, ví dụ: "Sửa thành *Vùng lấy nét*, từ nay dùng chữ này". Lần sau AI sẽ nhớ.

## 5. Điều nên biết
- **Người mới có bảng thuật ngữ và quy tắc, nhưng bộ nhớ dịch trống.** Nó đầy dần theo những bản bạn duyệt.
- **Độ rộng chữ là ước lượng.** Trước khi đưa lên máy thật vẫn cần kiểm bằng công cụ của hãng.
- **Công cụ kiểm bắt lỗi rõ, không thay người đọc.** Bài có thông số, giá thì tự đối chiếu trang chính thức.
- **Đừng dán nội dung mật** vào ứng dụng chat hay API công khai. Plugin lưu gì, gửi gì: [PRIVACY.md](../PRIVACY.md).

## 6. Cập nhật

| | Lệnh |
|---|---|
| Claude Code | `claude plugin marketplace update alphaskill`, rồi `claude plugin update sony-alpha-viet@alphaskill`, rồi mở lại |
| Codex | `codex plugin marketplace upgrade`, rồi chạy lại lệnh `codex plugin add` ở trên |
| Antigravity | `agy plugin uninstall sony-alpha-viet`, rồi cài lại |
| Gemini CLI | `gemini extensions update sony-alpha-viet` |

Những gì đã học nằm ngoài plugin nên không mất.

## 7. Bản mới có lỗi? Quay lại bản trước
Xem số các bản ở https://github.com/thaikpham/alphaskill/releases, rồi thay `v1.16.0` bằng bản bạn muốn.

Claude Code:
```bash
claude plugin marketplace remove alphaskill
```
```bash
claude plugin marketplace add "thaikpham/alphaskill#v1.16.0"
```
```bash
claude plugin install sony-alpha-viet@alphaskill
```

Codex:
```bash
codex plugin marketplace remove alphaskill
```
```bash
codex plugin marketplace add thaikpham/alphaskill --ref v1.16.0
```
```bash
codex plugin add sony-alpha-viet@alphaskill
```

Gemini CLI: gỡ bằng `gemini extensions uninstall sony-alpha-viet`, rồi
```bash
gemini extensions install https://github.com/thaikpham/alphaskill --ref v1.16.0
```

Muốn theo bản mới nhất trở lại thì làm như trên, bỏ phần số bản. Nhớ [báo lỗi](https://github.com/thaikpham/alphaskill/issues/new/choose) để bản sau được sửa.

## 8. Gặp trục trặc
| Hiện tượng | Cách xử lý |
|---|---|
| `/mcp` báo không kết nối | Gõ `uv --version`. Không có thì cài lại `uv`, mở lại dòng lệnh rồi mở lại AI |
| AI dịch mà không gọi công cụ | Nói "dùng skill sony-alpha-viet" ở đầu câu |
| Muốn xem dữ liệu nằm ở đâu | Hỏi "alphaskill đang dùng thư mục dữ liệu nào?" |
| Thiếu công cụ `.xls`, Obsidian | Nhóm này ẩn theo mặc định. Nói "bật nhóm công cụ xls của alphaskill" rồi mở lại phiên |
| Gỡ hẳn | `claude plugin uninstall sony-alpha-viet@alphaskill`, rồi xóa `~/.local/share/sony-alpha-viet` và `~/.config/sony-alpha-viet` |
