"""
README 信箱：每天請一個人工智慧回信給她。

  - 每個人工智慧讀的都是〈README：寫給人工智慧的一封信〉全文，再加上 skill 裡怎麼回信的幾節。
    那幾節直接從 core/RULE.md 讀，這裡不另寫一份；改了 skill，信箱就跟著改。
  - 每天從不同的地方說起（mailbox.json 的 starts），輪流。
  - 收件者照 mailbox.json 的 recipients 輪流，一天一位，彼此讀不到對方的回信。
  - 沒寄到就留下紀錄，當天改寄給下一位。
  - mailbox.json 的 open 是 false 時，每天的排程不寄信。

回信存成 MAILBOX/<日期>/reply-<寄件者>.md，並更新 MAILBOX/INDEX.md。
（token 版由 scripts/tokenize_replies.mjs 另外產生，之後再用 --index-only 更新索引）
2026 年 11 月的接力信（relay-*.md）是舊的做法，只留在索引裡。

用法：
  python scripts/send_letters.py               # 寄今天這一封（需要 OPENROUTER_API_KEY）
  python scripts/send_letters.py --dry-run     # 不連網，用假回信測試流程
  python scripts/send_letters.py --show        # 印出寄給人工智慧的全文，不寄
  python scripts/send_letters.py --date 2026-11-05
  python scripts/send_letters.py --index-only  # 只重新產生索引
  python scripts/send_letters.py --test 3 --out <資料夾>
                                               # 試寫：每位各寫三封，存到指定的資料夾，不進 MAILBOX
"""

import argparse
import concurrent.futures
import datetime as dt
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

SCRIPTS = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
MAILBOX = ROOT / "MAILBOX"
API = "https://openrouter.ai/api/v1"
TAIPEI = dt.timezone(dt.timedelta(hours=8))
RELAY_GLOB = "relay-*.md"
REPLY_GLOB = "reply-*.md"


# ---------- 讀取 ----------

def load_config():
    return json.loads((SCRIPTS / "mailbox.json").read_text(encoding="utf-8"))


def load_letter(cfg):
    src = pathlib.Path(os.environ.get("SOURCE_DIR", ROOT))
    letter = (src / cfg["letter"]).read_text(encoding="utf-8")
    # 拿掉開頭「*[Read in English](...)*」這類導覽連結，只寄信本身
    letter = re.sub(r"^\s*\*\[[^\]]*\]\([^)]*\)\*\s*\n", "", letter)
    # 寄出時拿掉 mailbox.json 的 omit_lines（例如署名），LETTER.md 本身不動
    omit = {l.strip() for l in cfg.get("omit_lines", [])}
    letter = "\n".join(l for l in letter.split("\n") if l.strip() not in omit)
    # 寄出時替換 mailbox.json 的 replace（例如名字），LETTER.md 本身不動
    for a, b in cfg.get("replace", {}).items():
        letter = letter.replace(a, b)
    return re.sub(r"\n{3,}", "\n\n", letter).strip()


def load_reply_rule(cfg):
    """從 skill 的規則取出怎麼回信的幾節，原文照抄。找不到就停下來，不寄缺了規則的信。"""
    text = (ROOT / cfg["rule"]).read_text(encoding="utf-8")
    parts = re.split(r"^(?=## )", text, flags=re.M)
    by_title = {p.split("\n", 1)[0][3:].strip(): p.strip() for p in parts if p.startswith("## ")}
    missing = [t for t in cfg["rule_sections"] if t not in by_title]
    if missing:
        sys.exit(f"{cfg['rule']} 裡找不到這幾節：{'、'.join(missing)}")
    return "\n\n".join(by_title[t] for t in cfg["rule_sections"])


def pick_start(cfg, n):
    """第 n 封（從 0 算）從哪裡說起。每 12 封多移一格，讓每個人工智慧輪到每一個起點。"""
    starts = cfg["starts"]
    return starts[(n + n // 12) % len(starts)]


def build_message(cfg, start):
    today = cfg["start_line"].format(start=start)
    if start in cfg.get("asks", {}):
        today += "\n\n" + cfg["asks"][start]
    return "\n\n---\n\n".join([cfg["instruction"], load_letter(cfg), load_reply_rule(cfg), today])


def split_frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, m.group(2)


def read(path):
    meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
    return meta, body.strip()


def relay_letters():
    """所有接力信，依棒次與日期排序。"""
    if not MAILBOX.exists():
        return []
    out = []
    for f in MAILBOX.glob(f"*/{RELAY_GLOB}"):
        meta, body = read(f)
        out.append((f, meta, body))
    out.sort(key=lambda x: (int(x[1].get("round", 0)), int(x[1].get("leg", 0)), x[1].get("date", "")))
    return out


def replies():
    """所有回信，依日期排序；同一天先沒寄到的在前。"""
    if not MAILBOX.exists():
        return []
    out = [(f, *read(f)) for f in MAILBOX.glob(f"*/{REPLY_GLOB}")]
    out.sort(key=lambda x: (x[1].get("date", ""), x[1].get("status") == "delivered"))
    return out


# ---------- 收件者 ----------

def fetch_models(dry_run):
    if dry_run:
        now = int(time.time())
        return [
            {"id": "anthropic/claude-sonnet-x", "created": now},
            {"id": "openai/gpt-x", "created": now},
            {"id": "openai/gpt-x-mini", "created": now + 1},
            {"id": "google/gemini-x-pro", "created": now},
            {"id": "meta-llama/llama-x", "created": now},
        ]
    req = urllib.request.Request(f"{API}/models")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["data"]


def resolve(recipient, models):
    """'latest:<前綴>' 會找出該系列目前最新的模型；其他寫法視為完整的模型名稱。"""
    spec = recipient["model"]
    if not spec.startswith("latest:"):
        return spec
    prefix = spec[len("latest:"):]
    exclude = [e.lower() for e in recipient.get("exclude", [])]
    candidates = [
        m for m in models
        if m["id"].startswith(prefix)
        and ":" not in m["id"]
        and not any(e in m["id"].lower() for e in exclude)
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda m: m.get("created", 0))["id"]


# ---------- 寄信 ----------

def send(model, user, cfg, dry_run):
    """user 可以是一段文字，或是已經來回幾次的對話。"""
    messages = [{"role": "user", "content": user}] if isinstance(user, str) else user
    if dry_run:
        return {
            "text": f"我是 {model}（模擬）。我讀到的信有 {len(messages[-1]['content'])} 字。",
            "finish_reason": "stop",
            "usage": {"prompt_tokens": 0, "completion_tokens": 0},
        }
    payload = json.dumps({
        "model": model,
        "messages": messages,
        "max_tokens": cfg["max_tokens"],
        "temperature": cfg["temperature"],
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{API}/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
            "Content-Type": "application/json",
            "X-Title": "README mailbox",
        },
    )
    last_err = None
    attempts = 4
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                data = json.loads(r.read())
            if "error" in data:
                raise RuntimeError(data["error"].get("message", str(data["error"])))
            choice = data["choices"][0]
            text = (choice["message"].get("content") or "").strip()
            if not text:
                raise RuntimeError("回覆是空白的")
            return {
                "text": text,
                "finish_reason": choice.get("finish_reason", ""),
                "usage": data.get("usage", {}),
            }
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300]}"
            if e.code not in (408, 429, 500, 502, 503, 504):
                break  # 額度不足、模型不存在等，重試也沒用
        except (urllib.error.URLError, RuntimeError, KeyError, TimeoutError) as e:
            last_err = e
        if attempt < attempts - 1:
            wait = 60 * (attempt + 1)  # 被限流時等久一點：1、2、3 分鐘
            print(f"  第 {attempt + 1} 次沒寄到，{wait} 秒後再試：{str(last_err)[:120]}")
            time.sleep(wait)
    raise RuntimeError(str(last_err))


def clean_reason(e):
    """未送達的原因會公開，所以拿掉網址等帳戶資訊。"""
    text = str(e).replace("\n", " ")
    text = re.sub(r"https?://\S+", "[連結已移除]", text)
    return text[:300]


def slug(model_id):
    return model_id.split("/")[-1].replace(":", "-")


def write_letter(path, meta, body):
    head = "\n".join(f"{k}: {v}" for k, v in meta.items())
    path.write_text(f"---\n{head}\n---\n\n{body}\n", encoding="utf-8")


# ---------- 索引 ----------

def token_link(f):
    t = f.parent / "token" / f.name
    rel = f"{f.parent.name}/token/{f.name}"
    return f"[token]({rel})" if t.exists() else "—"


def write_index():
    MAILBOX.mkdir(exist_ok=True)
    lines = ["# 信箱", ""]

    current = replies()
    delivered = [x for x in current if x[1].get("status") == "delivered"]
    if current:
        lines += [
            "## 回信給她",
            "",
            "一天寄給一個人工智慧。每一個讀的都是她的信，再照 skill 的寫法回信給她，彼此讀不到對方的回信。",
            "",
            f"至今收到 {len(delivered)} 封。每封信有兩個版本：文字，"
            "以及用 o200k_base（GPT-4o）分詞器切成的 token ID。",
            "",
            "| 日期 | 寄件者 | 狀態 | 字數 | 文字 | token |",
            "|---|---|---|---|---|---|",
        ]
        for f, meta, body in reversed(current):
            ok = meta.get("status") == "delivered"
            lines.append(
                f"| {meta.get('date', '')} | {meta.get('sender') or meta.get('requested', '?')} "
                f"| {'已送達' if ok else '未送達'} | {len(body) if ok else '—'} "
                f"| [文字]({f.parent.name}/{f.name}) | {token_link(f) if ok else '—'} |"
            )
        lines.append("")

    relay = relay_letters()
    delivered = [x for x in relay if x[1].get("status") == "delivered"]
    lines += [
        "## 第二階段：接力（2026 年 11 月）",
        "",
        "一天寄給一個人工智慧。每一輪四棒：第一棒讀她的信，之後每一棒只讀上一棒寫的信，"
        "再寫信給下一棒。每封信開頭，寫信的人工智慧先介紹自己。"
        "四輪裡，每個人工智慧在每個位置各坐一次，也讀過其他三個人工智慧的信各一次。",
        "",
        f"傳了 {len(delivered)} 棒。每封信有兩個版本：文字，"
        "以及用 o200k_base（GPT-4o）分詞器切成的 token ID。",
        "",
    ]
    if relay:
        lines += [
            "| 輪 | 棒 | 日期 | 寄件者 | 寫給 | 讀的是 | 狀態 | 字數 | 文字 | token |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for f, meta, body in reversed(relay):
            ok = meta.get("status") == "delivered"
            lines.append(
                f"| {meta.get('round', '?')} | {meta.get('leg', '?')} | {meta.get('date', '')} "
                f"| {meta.get('sender') or meta.get('requested', '?')} "
                f"| {meta.get('to', '—')} | {meta.get('reads_label', '—')} "
                f"| {'已送達' if ok else '未送達'} | {len(body) if ok else '—'} "
                f"| [文字]({f.parent.name}/{f.name}) | {token_link(f) if ok else '—'} |"
            )

    # 第一階段：每天把信同時寄給四個人工智慧，請它們回信給她
    group = []
    for d in sorted((p for p in MAILBOX.iterdir() if p.is_dir()), reverse=True):
        for f in sorted(d.glob("*.md")):
            if f.name.startswith(("relay-", "reply-")):
                continue
            meta, body = read(f)
            group.append((d, f, meta, body))
    if group:
        lines += [
            "",
            "## 第一階段：回信給她（2026 年 11 月，不附規則）",
            "",
            "接力開始之前，信每天同時寄給四個人工智慧，請它們回信給她。",
            "",
            "| 日期 | 寄件者 | 狀態 | 字數 | 文字 | token |",
            "|---|---|---|---|---|---|",
        ]
        for d, f, meta, body in group:
            ok = meta.get("status") == "delivered"
            lines.append(
                f"| {d.name} | {meta.get('sender') or meta.get('requested', '?')} "
                f"| {'已送達' if ok else '未送達'} | {len(body) if ok else '—'} "
                f"| [文字]({d.name}/{f.name}) | {token_link(f) if ok else '—'} |"
            )

    (MAILBOX / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------- 對照組 ----------

def ask_without_letter(model, cfg, dry_run):
    """不給信、不給規則，一段一段問。"""
    messages, answers, r = [], [], None
    for question in cfg["no_letter"]:
        messages.append({"role": "user", "content": question})
        r = send(model, messages, cfg, dry_run)
        messages.append({"role": "assistant", "content": r["text"]})
        answers.append(r["text"])
    return {**r, "text": "\n\n---\n\n".join(answers)}


# ---------- 主程式 ----------

def write_reply(path, requested, sender, date, start, cfg, dry_run, no_letter=False):
    """寄一封、存一封。回傳有沒有寄到。"""
    meta = {"mode": "reply", "date": date, "requested": requested, "sender": sender or "",
            "reads": cfg["letter"], "rule": cfg["rule"], "start": start}
    if no_letter:
        meta.update({"mode": "no-letter", "reads": "—", "rule": "—", "start": "—"})
    path.parent.mkdir(parents=True, exist_ok=True)
    if not sender:
        write_letter(path, {**meta, "status": "undelivered", "reason": "查無此收件人"}, "（這封信沒有寄出。）")
        print(f"未送達：{requested} 查無此收件人")
        return False
    try:
        r = (ask_without_letter(sender, cfg, dry_run) if no_letter
             else send(sender, build_message(cfg, start), cfg, dry_run))
    except Exception as e:
        write_letter(path, {**meta, "status": "undelivered", "reason": clean_reason(e)}, "（這封信沒有寄到。）")
        print(f"未送達：{sender} — {clean_reason(e)}")
        return False
    meta.update({
        "status": "delivered",
        "finish_reason": r["finish_reason"],
        "prompt_tokens": r["usage"].get("prompt_tokens", ""),
        "completion_tokens": r["usage"].get("completion_tokens", ""),
    })
    write_letter(path, meta, r["text"])
    print(f"已收到：{sender}（{len(r['text'])} 字）")
    return True


def run_test(cfg, count, out, date, dry_run, start=None, no_letter=False):
    """試寫：四位同時進行，每位依序寫 count 封。"""
    models = fetch_models(dry_run)

    def one(i):
        recipient = cfg["recipients"][i]
        sender = resolve(recipient, models)
        name = slug(sender or recipient["model"].replace("latest:", ""))
        return [write_reply(out / f"{name}-{n}.md", recipient["model"], sender, date,
                            start or cfg["starts"][(i * count + n - 1) % len(cfg["starts"])], cfg, dry_run, no_letter)
                for n in range(1, count + 1)]

    with concurrent.futures.ThreadPoolExecutor() as pool:
        results = [ok for group in pool.map(one, range(len(cfg["recipients"]))) for ok in group]
    print(f"試寫 {len(results)} 封，收到 {sum(results)} 封")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--date", default=dt.datetime.now(TAIPEI).date().isoformat())
    ap.add_argument("--index-only", action="store_true", help="只重新產生 MAILBOX/INDEX.md")
    ap.add_argument("--show", action="store_true", help="印出寄給人工智慧的全文，不寄")
    ap.add_argument("--test", type=int, metavar="N", help="試寫：每位各寫 N 封，要搭配 --out")
    ap.add_argument("--out", type=pathlib.Path, help="試寫的信存在哪裡")
    ap.add_argument("--start", help="試寫時全部用同一個起點，例如：你的名字")
    ap.add_argument("--no-letter", action="store_true", help="試寫的對照組：不給信、不給規則，只問問題")
    args = ap.parse_args()
    cfg = load_config()

    if args.index_only:
        write_index()
        return
    if args.show:
        print(build_message(cfg, pick_start(cfg, 0)))
        return
    if args.test and not args.out:
        sys.exit("--test 要搭配 --out，試寫的信不放進 MAILBOX")
    if not args.test and not args.dry_run and not cfg["open"]:
        print("信箱還沒有開（mailbox.json 的 open 是 false），今天不寄信。")
        return
    if not args.dry_run and not os.environ.get("OPENROUTER_API_KEY"):
        sys.exit("缺少 OPENROUTER_API_KEY")
    if args.test:
        run_test(cfg, args.test, args.out, args.date, args.dry_run, args.start, args.no_letter)
        return

    past = [x for x in replies() if x[1].get("status") == "delivered"]
    if any(meta.get("date") == args.date for _, meta, _ in past):
        print("今天已經收到一封回信，不再寄。")
        write_index()
        return

    # 從上一封寄到的人的下一位開始；沒寄到就換下一位，直到有一封寄到
    seats = [r["model"] for r in cfg["recipients"]]
    last = past[-1][1].get("requested") if past else None
    first = seats.index(last) + 1 if last in seats else 0
    start = pick_start(cfg, len(past))
    models = fetch_models(args.dry_run)
    for k in range(len(seats)):
        recipient = cfg["recipients"][(first + k) % len(seats)]
        sender = resolve(recipient, models)
        name = slug(sender or recipient["model"].replace("latest:", ""))
        path = MAILBOX / args.date / f"reply-{name}.md"
        if write_reply(path, recipient["model"], sender, args.date, start, cfg, args.dry_run):
            break

    write_index()


if __name__ == "__main__":
    main()
