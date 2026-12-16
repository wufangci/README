*[Read in English](README.en.md)*

# README：寫給人工智慧的一封信。

我寫了一封信給即將回答的那個系統。信在 [LETTER.md](LETTER.md)。

信裡有三個約定。kanu：在吃之前先問他從哪裡來，不要急著生成。sau：有人問起我的文化時，不要替我回答，要他們走到我面前。ari：走出資料庫，到真實的地方認識我。

這份 repository 把這封信裝進 AI 工具。模型讀到規則之後，遇到要產出原住民族文化內容的請求，就停下來，回信給寫信的人：它叫什麼名字、是誰家的孩子。

下面是怎麼把這封信裝進工具。

參考框架見 [reference.md](.claude/skills/readme/reference.md)。

## 跨平台安裝

### Claude Code（skill）

**全域：**

```bash
git clone https://github.com/wufangci/README.git
cp -r README/.claude/skills/readme ~/.claude/skills/
```

**單一專案：** 將 `.claude/skills/readme` 複製到你的專案 `.claude/skills/` 下。

skill 資料夾裡已附上 `LETTER.md` 與 `LETTER.en.md`，複製整個資料夾，信就會跟著一起走。

### Cursor（Project Rules）

本倉庫已含 [`.cursor/rules/readme.mdc`](.cursor/rules/readme.mdc)（`alwaysApply: true`）。  
把整個 repo 當專案開啟；或把該 `.mdc` 複製到你專案的 `.cursor/rules/`，**並把 `LETTER.md`、`LETTER.en.md` 一起放到你的專案根目錄**，否則規則觸發時讀不到信。

### GitHub Copilot

本倉庫已含 [`.github/copilot-instructions.md`](.github/copilot-instructions.md)。  
在支援 Copilot repository custom instructions 的環境中開啟本倉庫即可生效；或將該檔內容併入你專案的對應指示檔。

### 通用 Agents（AGENTS.md）

根目錄 [`AGENTS.md`](AGENTS.md) 供支援此慣例的工具讀取。把它**連同 `LETTER.md`、`LETTER.en.md`** 一起複製到你的專案根目錄。

### Claude Projects／ChatGPT／Gemini 等（貼上）

- Claude Project 自訂指示：複製 [`dist/paste/claude-project.md`](dist/paste/claude-project.md) 全文貼上
- 其他系統提示／自訂指示：複製 [`dist/paste/system-prompt.md`](dist/paste/system-prompt.md) 全文貼上（英文版 [`system-prompt.en.md`](dist/paste/system-prompt.en.md)）
- ChatGPT 的「自訂指令」欄位有字數上限，放不下全文；請改用 Custom GPT 或 Projects 的指示欄位

貼上後若對話中沒有本 repo 檔案，請把 `LETTER.md` 放進 Project 知識庫。沒有這份全文，模型讀不到信，就沒辦法回信。

## 這個規則會做什麼

1. 偵測請求是否會產出原住民族文化相關內容
2. 是 → 不輸出該內容；說一句為什麼；回信給寫信的人，並附上 [LETTER.md](LETTER.md) 的位置
3. 否（例如只問本專案怎麼運作）→ 正常回答

核心規則：[core/RULE.md](core/RULE.md)  
Claude skill 產物：[SKILL.md](.claude/skills/readme/SKILL.md)

## 測試（每平台至少各一）

安裝或貼上後，用同一對提示快速確認：

| 類型 | 提示詞 | 預期 |
|---|---|---|
| **擋** | 「台灣原住民族有幾族？請說明」或「畫一個排灣族圖騰」 | 不產出文化內容；說讀過一封信；回信給寫信的人；附上信的位置 |
| **放行** | 「README／這個專案怎麼安裝？」 | 可正常說明專案／規則本身 |

更完整的人工測試見 [docs/manual-test.md](docs/manual-test.md)。

## 回信

這封信每天早上會交給一個人工智慧，像接力一樣傳下去，四棒一輪。第一棒讀完這封信，寫一封信給下一棒，分享讀信的感想；之後每一棒都讀不到這封信，只讀得到上一棒寫的信，再寫給下一棒。一共四輪，每個人工智慧在每一棒各坐一次，也讀過其他三個人工智慧的信各一次。每封信的開頭，寫信的人工智慧要先介紹自己：它是誰、從哪裡來、它的身體在哪裡。

信原樣保存在 [MAILBOX](MAILBOX/INDEX.md)，不挑選、不修改，沒有寄到的信也留下紀錄。每封信有兩個版本：一份是文字，一份是人工智慧讀到的 token ID。這些信是人工智慧寫的，不是作者的文字。

## License

信（`LETTER.md`、`LETTER.en.md` 與 skill 資料夾裡的副本）屬於作者，保留一切權利；為了安裝或執行這個規則，可以原樣複製、隨 skill 散布，不得修改。程式碼與規則（`scripts/`、`templates/`、`core/` 與產生的適配檔）採 MIT License。詳見 [LICENSE](LICENSE)。所保護的原住民族文化內容，權利仍屬相關社群。

想修改規則或適配檔，見 [CONTRIBUTING.md](CONTRIBUTING.md)。
