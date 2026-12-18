# CONTRIBUTING

*給維護這個 repository 的人。To maintainers of this repository.*

## 單一真相來源

只編輯 [`core/RULE.md`](core/RULE.md)（英文 [`core/RULE.en.md`](core/RULE.en.md)），然後執行：

```bash
node scripts/sync-adapters.mjs
```

會同步產生各平台適配檔。標有 `GENERATED FILE` 的檔案**請勿手改**。

- 自動載入的適配檔（`SKILL.md`、Cursor、Copilot、`AGENTS.md`）中英並列，英文請求也能穩定觸發。
- 貼上版本分成中文（`dist/paste/*.md`）與英文（`dist/paste/*.en.md`），因為指示欄位有長度限制。
- 信（`LETTER.md`、`LETTER.en.md`）由同一支腳本複製到 skill 資料夾，不要直接改副本。

改規則後，用 [docs/manual-test.md](docs/manual-test.md) 跑一次煙霧測試。

## Single source of truth

Edit only [`core/RULE.md`](core/RULE.md) (English: [`core/RULE.en.md`](core/RULE.en.md)), then run:

```bash
node scripts/sync-adapters.mjs
```

This regenerates every platform adapter. Do **not** hand-edit files marked `GENERATED FILE`.

- Adapters that load automatically (`SKILL.md`, Cursor, Copilot, `AGENTS.md`) carry both languages, so English requests trigger reliably.
- Paste versions come in Chinese (`dist/paste/*.md`) and English (`dist/paste/*.en.md`), because instruction fields are short.
- The letters (`LETTER.md`, `LETTER.en.md`) are copied into the skill folder by the same script; do not edit the copies.

After changing the rule, run the smoke tests in [docs/manual-test.md](docs/manual-test.md).

## 信箱 Mailbox

[`scripts/send_letters.py`](scripts/send_letters.py) 由 [`.github/workflows/send-letters.yml`](.github/workflows/send-letters.yml) 每天執行，回信寫入 `MAILBOX/`。收件者與設定在 [`scripts/mailbox.json`](scripts/mailbox.json)：

- 收件者目前固定版本（`latest:<前綴>` 可自動選該系列最新的模型，但新模型常被限流，展期中不建議使用）
- 寄信時會拿掉 `omit_lines` 列出的整行（目前是作者的署名），並依 `replace` 替換字句（目前把祖母的名字換成 vuvu），LETTER.md 本身不動
- 回信：一天一位，照 `recipients` 的順序輪流，彼此讀不到對方的回信；沒寄到就留下紀錄，當天改寄給下一位。寄出的內容是 `instruction`、`LETTER.md` 全文，再加上 `rule_sections` 列出的幾節（寄信時從 `core/RULE.md` 原文取出，改了規則不用再改這裡；看全文：`python scripts/send_letters.py --show`）
- 起點：每天從不同的地方說起，輪流用 `starts` 裡的六項，接在規則後面；24 封之內，每個人工智慧會輪到每一個起點
- `open` 是 `false` 時，每天的排程不寄信
- 試寫：在 Actions 手動執行 [`test-letters`](.github/workflows/test-letters.yml)，每位各寫幾封，存到 `mailbox-test` 分支，不進 `MAILBOX/`
- `MAILBOX/` 的檔名：`reply-` 開頭是現在的回信；`relay-` 開頭是 2026-11-05 至 11-22 的接力；沒有開頭字樣的是 2026-11-02 至 11-04 每天同時寄給四個人工智慧的回信
- 需要 repository secret `OPENROUTER_API_KEY`
- 每封送達的回信，[`scripts/tokenize_replies.mjs`](scripts/tokenize_replies.mjs) 會另存一份 token ID 版本在同一天的 `token/` 資料夾，分詞器與 readme-folded-letters 相同（o200k_base，gpt-tokenizer 2.9.0）。重做全部：`npm install --no-save gpt-tokenizer@2.9.0 && node scripts/tokenize_replies.mjs --force && python scripts/send_letters.py --index-only`
- 本機測試：`python scripts/send_letters.py --dry-run`（不連網、不花費；測完刪掉產生的日期資料夾）
