# -*- coding: utf-8 -*-
"""
静岡県教育委員会「高等学校等卒業者の卒業後の状況調査」の各年の PDF を取得する。

ファイル名を決め打ちにせず、公開ページのリンク文字（「令和○年度高等学校等卒業者の卒業後の状況調査」）から探す。
取得済みのファイルは再ダウンロードしない。リクエストの間は数秒空ける。

出典：静岡県教育委員会「高等学校等卒業者の卒業後の状況調査」

使い方:
    python scripts/fetch_shizuoka_sotsugo.py
"""
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen

import lxml.html

PAGE = "https://www.pref.shizuoka.jp/kodomokyoiku/school/kyoiku/1003789/1003803/1031506.html"
OUT_DIR = Path("data/raw/shizuoka_sotsugo")
MANIFEST = OUT_DIR / "manifest.json"
USER_AGENT = "public-statistics-fetcher (GitHub Actions; monthly, low frequency)"


def get(url):
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=120) as r:
        return r.read()


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"source_page": PAGE, "files": {}}
    doc = lxml.html.fromstring(get(PAGE).decode("utf-8", errors="replace"))
    targets = []
    for a in doc.iter("a"):
        text = re.sub(r"\s", "", a.text_content())
        m = re.search(r"(令和|平成)(\d+|元)年度高等学校等卒業者の卒業後の状況調査", text)
        if m and a.get("href", "").lower().endswith(".pdf"):
            nendo = (2018 if m.group(1) == "令和" else 1988) + (1 if m.group(2) == "元" else int(m.group(2)))
            targets.append((nendo, urljoin(PAGE, a.get("href")), text))
    if not targets:
        sys.exit("対象のリンクが見つかりませんでした。ページの構成が変わった可能性があります。")
    new = 0
    for nendo, url, text in sorted(targets):
        # 「令和6年度」の調査＝令和6年3月の卒業者（年度は調査の年度。卒業は同じ年の3月）
        name = f"sotsugo_{nendo}.pdf"
        path = OUT_DIR / name
        if path.exists() and manifest["files"].get(name, {}).get("url") == url:
            continue
        time.sleep(3)
        body = get(url)
        path.write_bytes(body)
        manifest["files"][name] = {"調査年度": nendo, "卒業": f"{nendo}年3月", "url": url, "link_text": text, "page": PAGE,
                                   "bytes": len(body), "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        new += 1
        print(f"取得: {name} <- {url}")
    print(f"対象 {len(targets)} 件（{min(t[0] for t in targets)}～{max(t[0] for t in targets)}年度）、新規取得 {new} 件")
    if new:
        manifest["files"] = dict(sorted(manifest["files"].items()))
        manifest["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
