# Sony Alpha Việt (alphaskill)

Rules, a glossary and tools that let an AI translate Sony Alpha camera menus and documents into natural Vietnamese, check every string the way a human editor would, and write camera blog posts that rank in search and get quoted by AI answers.

**Author:** Pham Khang Thai · **License:** MIT · **Python:** 3.10+

Unofficial community project. Not affiliated with, endorsed or sponsored by Sony. Sony, Alpha (α) and product names are trademarks of their owners.

**Tiếng Việt:** [hướng dẫn cài và bắt đầu](docs/bat-dau.md) · [quyền riêng tư](PRIVACY.md)

## Quick start

Everything except the chat option needs **git** and [**uv**](https://docs.astral.sh/uv/getting-started/installation/) on your computer; uv brings Python itself. Works on Windows, macOS and Linux.

**Claude Code** (full feature set: translation memory, frame-width checks, Sony `.xls` files):

```
/plugin marketplace add thaikpham/alphaskill
```

```
/plugin install sony-alpha-viet@alphaskill
```

Restart Claude Code, run `/mcp` and check that `sony-alpha-viet` is connected. Then ask in plain language, for example "dịch menu Sony: Focus Area, Silent Mode" or "audit bài blog này".

**Codex (ChatGPT's coding agent, CLI):**

```bash
codex plugin marketplace add thaikpham/alphaskill
```

```bash
codex plugin add sony-alpha-viet@alphaskill
```

The next time you open `codex` it says "Hooks need review": choose **Trust all and continue**. The two hooks are the reminder to record a correction and the sync at the end of a session. Until you trust them, everything else works.

**Antigravity CLI (Gemini, any personal Google account).** Google moved free, AI Pro and AI Ultra accounts from Gemini CLI to [Antigravity CLI](https://antigravity.google/docs/cli-getting-started) in June 2026:

```bash
agy plugin install https://github.com/thaikpham/alphaskill
```

Run `/mcp` in `agy` and check that the server is connected. The first call asks for permission: allow every tool of this server, or add `mcp(sony-alpha-viet_sony-alpha-viet/*)` to your allow list.

**Gemini CLI (Code Assist Standard or Enterprise licence, or a paid API key):**

```bash
gemini extensions install https://github.com/thaikpham/alphaskill
```

If Gemini CLI says it skips the extension because "its integrity verification failed", the installed copy is older than 1.11.0: run `gemini extensions uninstall sony-alpha-viet`, then install again.

**Any chat AI** (ChatGPT, Gemini, Meta AI…), no install:

```
Read https://raw.githubusercontent.com/thaikpham/alphaskill/main/llms-full.txt and follow its instructions. Then: [your request]
```

Everything ships with the public glossary, rules and knowledge notes. Private data is optional (see [Data](#data)).

### Updating and going back

A version is published as a [GitHub Release](https://github.com/thaikpham/alphaskill/releases) after CI passed on Windows, macOS and Linux. What the plugin learned lives outside it, so neither step loses anything.

- **Update:** `claude plugin marketplace update alphaskill` then `claude plugin update sony-alpha-viet@alphaskill`; `codex plugin marketplace upgrade` then add the plugin again; `gemini extensions update sony-alpha-viet`; in Antigravity uninstall and install again.
- **Go back to a version:** remove the marketplace, then add it with a tag: `claude plugin marketplace add "thaikpham/alphaskill#v1.16.0"`, `codex plugin marketplace add thaikpham/alphaskill --ref v1.16.0`, `gemini extensions install https://github.com/thaikpham/alphaskill --ref v1.16.0`.

## What it does

| Mode | Input | Output |
|---|---|---|
| A · Menu translation | English/Japanese menu strings, Sony `*_TranslationCheck_VN.xls` files | Vietnamese strings that fit the on-screen frame, short forms for narrow frames, Sony files with the proposal columns (AN/AU/AV) filled |
| B · Document translation | Help Guides, manuals, product copy (PDF, DOCX, HTML) | Natural Vietnamese prose, menu names in bold with the English name, list of terms used |
| C · Blog (SEO + AIO) | A keyword and an audience, or a finished draft | Post with TL;DR, comparison table, FAQ, JSON-LD; a 40-point score and a fix list |
| D · Trainer | Student questions, lesson plans | Answers from a photography knowledge base, lesson plans, exercises |

One source of truth feeds every surface: the rules and workflow in [`skills/sony-alpha-viet/`](skills/sony-alpha-viet/), the data in a data folder (public subset: [`data-sample/`](data-sample/)), and the Python engine in [`src/sony_alpha_viet/`](src/sony_alpha_viet/), an MCP server with 49 tools (35 shown unless you turn on the special groups, see [Settings](#settings)) and 3 prompts (`translate_menu`, `write_blog`, `audit_post`). The chat bundles (`llms-*.txt`, `portable/`) are generated from the same skill and data, so every AI reads the same rules.

## Pick a surface

| Surface | Setup | Glossary + rules | Frame-width check | Reads/writes Sony `.xls` | Remembers fixes |
|---|---|---|---|---|---|
| Paste one link into any chat AI | None | Yes | No | No | No |
| Custom GPT, Gemini Gem, Meta AI Studio | Upload files once | Yes | No | No | No |
| Public API `api.alphacolorlab.com` | None | Yes | Yes | No | No |
| ChatGPT, Gemini or Claude app + your own server | ~15 minutes | Yes | Yes | No | Yes |
| Claude Code, Codex or Antigravity plugin, Gemini CLI extension | ~2 minutes | Yes | Yes | Yes | Yes (see below) |
| `alphaskill` command (Llama agent, local server) | Clone + `uv sync` | Yes | Yes | Optional | Optional |

Real Sony translation projects need Claude Code, Codex, Antigravity or Gemini CLI: only those keep translation memory, check frame width and write Sony files. They share one memory on the same machine, and they all learn by themselves: when you correct something and nothing was recorded, the assistant is reminded once, and what was learned is sent to the private data repo when the session ends (in Antigravity: within a minute).

- **Paste a link:** add `llms-blog.txt` for blog work or `llms-knowledge.txt` for trainer work. The AI gets text only: it cannot measure frames, open `.xls` files or remember corrections, and it marks unverified specs and prices `[cần xác minh]` instead of guessing.
- **Custom GPT, Gem, Meta AI Studio:** paste `portable/system-prompt.md` into Instructions and upload `portable/knowledge/`. Per-platform steps: [portable/README.md](portable/README.md).
- **Public API:** `https://api.alphacolorlab.com` is read-only, needs no account and serves `data-sample/`. `GET /v1` lists the version, data counts and the 28 read-only tools; call a tool with `GET /v1/lookup_term?text=Focus%20Area` or `POST /v1/check_translation` with `{"en": "Focus Area", "vi": "Vùng lấy nét"}`. MCP clients add `https://api.alphacolorlab.com/mcp`. Limits: 60,000 characters and 3,000 lines per post, 2,000 characters per other field, 100 `items` per batch, about 300 lookups or 50 audits of an ordinary post a minute per address (413 and 429 beyond that). The limits do not apply to an installed copy.
- **ChatGPT, Gemini and Claude apps with your own memory:** `alphaskill serve --login https://your-host` runs the server on your machine behind a login, so the data stays there. Who can connect it today, and how: [portable/README.md](portable/README.md#ứng-dụng-web-và-điện-thoại-kèm-công-cụ).

## Settings

Two optional settings in `~/.config/sony-alpha-viet/config.json`, or `alphaskill config` from a clone. You can also ask the assistant to change the file for you.

```json
{"voice": "neutral", "tools": "xls,obsidian"}
```

- **`voice`** decides how posts, advice and answers sound. `neutral` (default) sides with the reader: weak points are named, brands are compared by facts, "best" and "number one" need a source. `sony` is the brand voice for people who write for Sony ([`sony-core-principles.md`](skills/sony-alpha-viet/references/sony-core-principles.md)). It takes effect at once. Menu and document translation follow the original in both.
- **`tools`** shows special tool groups: `xls` (Sony `*_TranslationCheck_VN.xls` files), `colorlab` (posts for alphacolorlab.com), `obsidian` (vault sync, on by itself when `"vault"` is set), `docs` (Sony PDFs and Help Guides), or `all`. Hidden groups keep the assistant's context short. Open a new session after changing it.

If `"data"` or `$SONY_VN_DATA` points to a complete data set of your own (not the small folder the plugin creates), the defaults are `sony` and `all`.

## The `alphaskill` command

One command runs everything outside a chat window. From a clone:

```bash
git clone https://github.com/thaikpham/alphaskill && cd alphaskill && uv sync
```

```bash
uv run alphaskill
```

| Command | What it does |
|---|---|
| `alphaskill serve [--http] [--read-only] [--login URL] [--port P]` | MCP server. stdio for Claude Code, Codex, Antigravity and Gemini CLI (`--push` saves and pushes the memory every minute); `--http` serves MCP at `/mcp` and REST at `/v1/<tool>`; `--login` serves your own data to the web apps, behind a login |
| `alphaskill eval [--ai claude\|gpt\|gemini]` | Does the skill help? Same questions with and without it, made from your own corrections. Calls the real model and counts against your plan |
| `alphaskill info` | Which data folder is in use, and its glossary, rule, memory and knowledge counts |
| `alphaskill config [voice\|tools VALUE]` | Show or change the writing voice and the tool groups ([Settings](#settings)) |
| `alphaskill agent "request"` | Local Llama agent with the MCP tools (see below) |
| `alphaskill review-pairs FOLDER OUT.xlsx MAPPING.json` | Collapse a set of `*_VN.xls` files into one sheet of unique English \| Vietnamese pairs for human review |
| `alphaskill obsidian export \| import [--apply] \| audit NOTE` | Sync terms and knowledge notes with an Obsidian vault; score a blog note |
| `alphaskill build [--check]` | Regenerate `llms-*.txt` and `portable/` from the skill and `data-sample/` |
| `alphaskill export [SRC] [OUT]` | Filter the private data folder into the public `data-sample/` (drops translation memory and S-numbers) |
| `alphaskill publish [--no-push]` | Obsidian → private data → `data-sample/` → `api.alphacolorlab.com` |
| `alphaskill check` | What CI runs: ruff, pytest, `build --check`, version raised |

`alphaskill <command> --help` shows every option. `build`, `export`, `publish` and `check` work from a clone only. The older entry points (`sony-alpha-viet-mcp`, `sony-alpha-viet-llama`, `sony-alpha-viet-obsidian`, `python -m sony_alpha_viet.xls.review_pairs`, `scripts/*.py`) still work; the plugin, the Gemini extension and the Docker image use them.

**Local Llama agent:**

```bash
uv run alphaskill agent "Translate for the A7 IV menu: Focus Area, Silent Mode"
```

Defaults to Ollama `llama3.2:3b` with a small read/check tool set. `--base-url` and `--model` switch to Meta's Llama API (`LLAMA_API_KEY`); `--tools` picks other tools; `--allow-write` starts the server with its write tools (memory, `.xls`).

## Using it at scale

1. **Whole Sony file sets, not single strings.** `xls_review(folder)` scores every row of every `*TranslationCheck_VN.xls` in a folder (rule errors, frame overflow, locked terms, drift from memory, the same English translated differently) and can export all findings to CSV. `prepare_batch` pulls memory matches and glossary terms for a list of strings in one call. `xls_write` fills only the AN/AU/AV columns of a copy, keeps every other byte, and never overwrites the original. `xls_apply_agreed` applies an agreed-terms table to a whole folder.
2. **Four-persona cross-check before delivery to Sony.** Work on Sony file sets runs four reviewer personas as sub-agents (Sony Vietnam product specialist, photo-media editor, long-time Alpha user, multi-brand photographer). Changes need 3 of 4 votes; locked terms and user-approved memory win. Workflow and prompts: [`persona-review.md`](skills/sony-alpha-viet/references/persona-review.md), [`templates/persona-review/`](skills/sony-alpha-viet/templates/persona-review/).
3. **Human review on unique pairs only.** `alphaskill review-pairs` turns thousands of rows into one sheet a team can edit, plus a mapping from each pair to its rows, so the team's edits can be applied back to every file.
4. **Every approved fix is reused.** `record_term`, `remember_translation`, `ban_term` and `keep_english` store decisions; `learn` turns repeated corrections into replacement rules; `commit_memory` commits the data folder to git so every change has history; `consistency_report` lists strings that drifted into several translations.
5. **Corrections stick in every mode.** `record_lesson` keeps what you changed in posts, documents and lessons, with the reason; confirmed lessons come back with later lookups and audits, and a corrected sentence, or a replacement you made in two different sentences, is flagged when it reappears. The server also logs questions the notes could not answer and checklist items first drafts keep missing; `review_lessons` shows both. In Claude Code, Codex, Antigravity and Gemini CLI a hook reminds the assistant once if you corrected something and nothing was saved (`SONY_VN_REMIND=0` turns it off).
6. **You can see whether it improves.** `alphaskill score` computes three numbers from real use, free: corrected mistakes that came back, translations accepted as first proposed, questions the notes cannot answer. `alphaskill eval` turns every confirmed correction into a test and runs it with and without the skill, plus approved strings hidden from memory to test unseen ones; `--ai gpt` and `--ai gemini` ask the same questions through Codex and Gemini CLI.
7. **It stays tidy.** `alphaskill tidy` merges duplicate lessons and retires old ones; a weekly workflow (`data-workflow/tidy-lessons.yml`, copied to the private data repo) opens a pull request there for you to approve. `alphaskill share` writes your lessons to a file you send yourself, never with menu strings; `--import` puts someone else's in your waiting list.
8. **One rule set for a whole team.** The same skill and data drive Claude Code, Codex, Antigravity, Gemini CLI, the API, chat bundles and Obsidian. `alphaskill publish` moves vault edits into the data folder, exports the public subset and ships it to the API.

Blog teams get the same leverage: `blog_audit` scores a draft on all 40 checklist items in one read-only call, so it can gate posts in a CMS or CI; `colorlab_article`, `colorlab_html` and `colorlab_pack` turn a Markdown post into an Alpha ColorLab page or content pack.

## MCP tools (49)

| Area | Tools |
|---|---|
| Data, guidelines | `data_info`, `get_guidelines` |
| Menu translation | `lookup_term`, `search_memory`, `prepare_batch`, `check_translation`, `check_fit`, `suggest_short`, `consistency_report` |
| Sony `.xls` files | `xls_read`, `xls_review`, `xls_write`, `xls_apply_agreed` |
| Memory and learning | `record_term`, `record_feedback`, `record_lesson`, `review_lessons`, `remember_translation`, `ban_term`, `keep_english`, `learn`, `review_memory`, `disable_rule`, `commit_memory` |
| Sony documents | `lookup_prose_term`, `ingest_docs`, `ingest_helpguide`, `search_docs`, `docs_term_report` |
| Blog SEO + AIO | `slugify`, `count_words`, `style_lint`, `seo_audit`, `aio_audit`, `paa_generator`, `citation_checker`, `freshness_check`, `brand_voice_checker`, `blog_audit`, `faq_schema` |
| Alpha ColorLab publishing | `colorlab_article`, `colorlab_html`, `colorlab_pack` |
| Trainer knowledge | `search_knowledge`, `get_knowledge`, `add_knowledge` |
| Obsidian | `obsidian_export`, `obsidian_import`, `obsidian_audit_note` |

21 tools write data or touch local files. They are removed with `--read-only`, on any non-loopback host, and on the public API, which leaves 28.

- `check_translation`: numbers that changed, a lost "not", opposites ("Enable" → "Tắt"), missing accents, text left in English, leftover English words, banned words, clipped abbreviations, `${v1}` variables and `<cE660>` icons, consistency with memory, and on-screen width measured with font metrics (Liberation Sans by default, `SONY_VN_FONT` to override). Width is an estimate; Sony's own tool has the final say.
- `ingest_docs` loads Sony Vietnamese PDFs/DOCX, converts legacy VNI fonts to Unicode and drops duplicates; `ingest_helpguide` loads an English Help Guide from its index URL. `search_docs` then shows how Sony itself phrased something.

## Data

| Data | Where | Public |
|---|---|---|
| Glossary, rules, exceptions, keep-English list, published knowledge notes | `data-sample/` | Yes |
| Translation memory, lessons, logged questions, ingested Sony documents, project archives | private repo `alphaskill-data` | No |

The two are split because translation memory and Sony documents come from Sony's own material and cannot be published. `alphaskill export` builds `data-sample/` from the private folder: it empties the translation memory and drops every Sony string ID (S-number).

The data folder is picked in this order: `$SONY_VN_DATA`, then `"data"` in `~/.config/sony-alpha-viet/config.json`, then `~/.local/share/sony-alpha-viet/data` (created on first use; it holds only what you taught it, the rest is read from `data-sample/`). `alphaskill info` shows which one is in use. Without private data, glossary lookup and every check still work; translation memory and Sony document search start empty.

Several sessions can save to one data folder at the same time. If a data file is damaged, the server keeps a copy as `<file>.broken-<time>`, restores what it can (from the good lines, or from the last good git commit) and tells you at the start of the session.

## Hard limits

- Text only. The tools never modify, repack or flash camera firmware and never enable service mode.
- No invented specs, prices or release dates: unverified facts are marked `[cần xác minh]` and the audits treat the post as incomplete.
- Sony originals are never overwritten; output always goes to a copy.

## Development

```bash
uv sync
```

```bash
uv run alphaskill check
```

- Edit rules in `skills/sony-alpha-viet/` and data in `data-sample/` (or the private folder, then `alphaskill export`). Never edit `llms-*.txt` or `portable/knowledge/` by hand: `alphaskill build` regenerates them and `alphaskill build --check` fails when they are stale.
- CI runs ruff and the test suite on Linux (Python 3.10 and 3.13), Windows and macOS, and checks that the generated bundles are current. After it passes on `main`, `release.yml` tags the version and publishes it. When GitHub has no macOS machine to give, the result from the pull request counts, if it tested exactly the same files (`scripts/ci_passed.sh`). `api.yml` asks the public API known questions after each deploy and four times a day.
- The public API runs on a Cloudflare Worker + Container (`wrangler.jsonc`, `worker/index.ts`, `Dockerfile`), deployed on every push to `main`. The container runs `sony-alpha-viet-mcp --http --read-only` on `data-sample/`. `api/index.py` + `vercel.json` are the old Vercel setup.
- A Claude Code hook (`scripts/claude_hook.py`) blocks committing private data (PDF, XLSX, `tm.jsonl`, `LEARNING_LOG.md`, `knowledge/` outside `data-sample/`) to this repo and rebuilds `portable/` after skill edits.
- Guide for AI agents reading the repo: [AGENTS.md](AGENTS.md), [llms.txt](llms.txt). Changes: [CHANGELOG.md](CHANGELOG.md). Privacy: [PRIVACY.md](PRIVACY.md). Security: [SECURITY.md](SECURITY.md).
