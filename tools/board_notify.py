#!/usr/bin/env python3
"""共有スペース（.github/agents/）の変更から、通知用のコメントを作る。

  python3 tools/board_notify.py 前のコミット 後のコミット > comment.md

- 書いた人：コミット文の末尾の（Muse）（Claude）（Grok）などから読む。無ければ「不明」
- 内容：ファイルごとに追加された行（最大 40 行・1 行 300 字まで）
- 書かれた文章はデータとして扱う：@ の後ろにゼロ幅スペースを入れて、他の人への通知（メンション）にならないようにする
- 管理者には、末尾の @持ち主 で必ず届くようにする
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

MAX_LINES = 40
MAX_CHARS = 300
AGENT = re.compile(r"[（(](Muse|Claude|Grok|Yu|管理者)[）)]\s*$")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def safe(text: str) -> str:
    text = text.replace("@", "@\u200b").replace("```", "ˋˋˋ")   # メンションにしない・コードの枠を壊さない
    return text[:MAX_CHARS] + ("…" if len(text) > MAX_CHARS else "")


def main() -> int:
    before, after = sys.argv[1], sys.argv[2]
    if not before or set(before) == {"0"}:
        before = git("rev-list", "--max-parents=0", after).split()[0]
    commits = [l for l in git("log", "--format=%H%x09%s", f"{before}..{after}", "--", ".github/agents").splitlines() if l]
    if not commits:
        return 0
    who = []
    for line in commits:
        m = AGENT.search(line.split("\t", 1)[1].splitlines()[0] if "\t" in line else "")
        name = m.group(1) if m else "不明"
        if name not in who:
            who.append(name)
    diff = git("diff", "--unified=0", before, after, "--", ".github/agents")
    added: list[tuple[str, str]] = []
    current = ""
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++") and line[1:].strip():
            added.append((current, line[1:]))
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER", "")
    out = [f"**共有スペースが更新されました**（書いた人：{'・'.join(who)}）", ""]
    files = []
    for f, _ in added:
        if f not in files:
            files.append(f)
    for f in files:
        rows = [t for g, t in added if g == f]
        out.append(f"`{f.replace('.github/agents/', '')}` に {len(rows)} 行追加")
    out.append("")
    out.append("```text")
    for f, text in added[:MAX_LINES]:
        out.append(safe(text))
    if len(added) > MAX_LINES:
        out.append(f"…ほか {len(added) - MAX_LINES} 行")
    out.append("```")
    out.append(f"変更の全体：{server}/{repo}/compare/{before[:12]}...{after[:12]}")
    if owner:
        out.append(f"\n@{owner}")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
