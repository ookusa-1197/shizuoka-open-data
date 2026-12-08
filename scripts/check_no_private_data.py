# -*- coding: utf-8 -*-
"""
非公開データの持ち込みを止めるための点検。
リポジトリに含まれるファイルの名前と、表の列名・先頭部分に、非公開データや個人情報らしい
言葉が含まれていたら、エラーで止める。

利用者固有の言葉（社内のシステム名など）は、ファイルに書かず、環境変数 GUARD_EXTRA_WORDS
（カンマ区切り。GitHub では Secrets に登録）で追加する。

使い方:
    python scripts/check_no_private_data.py
"""
import os
import re
import subprocess
import sys
from pathlib import Path

# ファイル名に含まれていたら止める言葉
NAME_WORDS = ["個人情報", "顧客", "名簿", "会員", "社外秘", "非公開", "confidential", "private"]
EXTRA = [w.strip() for w in os.environ.get("GUARD_EXTRA_WORDS", "").split(",") if w.strip()]
NAME_WORDS += EXTRA
# 表の中身（先頭部分）に含まれていたら止める言葉
CONTENT_WORDS = ["氏名", "生年月日", "住所番地", "マンション名", "電話番号", "メールアドレス", "会員番号"] + EXTRA
TEXT_EXT = {".csv", ".tsv", ".json", ".txt", ".md"}
SKIP = {"scripts/check_no_private_data.py", "CLAUDE.md", "README.md"}


def tracked_files():
    out = subprocess.run(["git", "-c", "core.quotepath=false", "ls-files", "--cached", "--others", "--exclude-standard"],
                         capture_output=True, text=True, check=True).stdout
    return [Path(x) for x in out.splitlines() if x]


def main():
    problems = []
    for f in tracked_files():
        s = f.as_posix()
        if s in SKIP:
            continue
        if any(w in s for w in NAME_WORDS):
            problems.append(f"ファイル名に非公開データらしい言葉: {s}")
        if f.suffix.lower() in TEXT_EXT and f.exists():
            head = f.read_text(encoding="utf-8", errors="ignore")[:20000]
            hit = [w for w in CONTENT_WORDS if w in head]
            if hit:
                problems.append(f"中身に個人情報らしい言葉 {hit}: {s}")
        if f.suffix.lower() in {".xls", ".xlsx"} and not re.match(r"data/raw/[^/]+/", s):
            problems.append(f"許可されていない場所の表計算ファイル: {s}")
    if problems:
        print("非公開データ・個人情報の可能性があるため、処理を止めました。", file=sys.stderr)
        for p in problems:
            print("  - " + p, file=sys.stderr)
        sys.exit(1)
    print("点検OK：非公開データらしいファイルは見つかりませんでした。")


if __name__ == "__main__":
    main()
